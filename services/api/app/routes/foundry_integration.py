"""Durable, signed delivery and event reconciliation for Nexora Foundry."""
from __future__ import annotations
import hashlib, hmac, json, time
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db import get_db
from app.domain.authority import require_chairperson
from app.models import FoundryAssignmentOutbox, FoundryIntegrationCursor, FoundryIntegrationEvent, ResponsibilityRecord, User
from app.routes.auth import get_current_user
from app.settings import settings

router = APIRouter(prefix="/api/v1/integrations/foundry", tags=["foundry-integration"])
OPEN = {"assigned", "accepted", "in_progress", "blocked", "changes_requested"}
EVENT_STATUS = {"work_started":"in_progress","work_blocked":"blocked","work_resumed":"in_progress","work_submitted":"submitted","work_reopened":"in_progress"}

def configured() -> bool:
    return bool(settings.foundry_api_base_url.strip() and len(settings.foundry_integration_secret) >= 32)

def _canonical(method: str, path: str, timestamp: str, body: bytes) -> bytes:
    # Must remain byte-for-byte compatible with Foundry's HMAC contract.
    return b"\\n".join((method.upper().encode(), path.split("?")[0].encode(), timestamp.encode(), body))

def _request(method: str, path: str, payload: dict | None = None) -> dict:
    if not configured():
        raise RuntimeError("Foundry integration is not configured.")
    body = json.dumps(payload, separators=(",", ":"), sort_keys=False).encode() if payload is not None else b""
    stamp = str(int(time.time()))
    signature = hmac.new(settings.foundry_integration_secret.encode(), _canonical(method, path, stamp, body), hashlib.sha256).hexdigest()
    headers = {"X-Nexora-Council-Timestamp":stamp,"X-Nexora-Council-Signature":"sha256="+signature,"Accept":"application/json","Content-Type":"application/json"}
    url = settings.foundry_api_base_url.strip().rstrip("/") + path
    req = Request(url, data=body if method.upper() != "GET" else None, headers=headers, method=method.upper())
    try:
        with urlopen(req, timeout=10) as response:
            value = json.loads(response.read(512*1024).decode())
            if not isinstance(value, dict): raise ValueError("Expected an object response.")
            return value
    except HTTPError as exc:
        raise RuntimeError(f"Foundry returned HTTP {exc.code}.") from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise RuntimeError("Foundry is unreachable or returned invalid JSON.") from exc

def enqueue_accepted_responsibility(db: Session, item: ResponsibilityRecord) -> FoundryAssignmentOutbox:
    existing = db.scalar(select(FoundryAssignmentOutbox).where(FoundryAssignmentOutbox.responsibility_id==item.id, FoundryAssignmentOutbox.responsibility_version==item.version))
    if existing: return existing
    ref = f"NXC-RESP-{item.id}-V{item.version}"
    payload = {
        "assignment_ref":ref,"responsibility_ref":item.reference,"responsibility_version":item.version,
        "title":item.title,"purpose":item.purpose,"deliverable":item.deliverable,
        "acceptance_criteria":item.acceptance_criteria,"scope_description":item.scope_description,
        "scope_reference":item.scope_reference,"organisational_level":item.organisational_level,
        "responsibility_class":item.responsibility_class,"parent_seat_slug":item.parent_seat_slug,
        "accountable_owner_ref":str(item.accountable_owner_user_id),"assignee_ref":str(item.assignee_user_id),
        "reviewer_ref":str(item.reviewer_user_id),"due_at":item.due_at.isoformat() if item.due_at else None,
        "authority_basis_reference":item.authority_basis_reference,
    }
    row=FoundryAssignmentOutbox(responsibility_id=item.id,responsibility_version=item.version,assignment_ref=ref,payload_json=json.dumps(payload,sort_keys=True),status="pending")
    db.add(row); db.flush()
    return row

def dispatch_pending_assignments(db: Session, limit: int=20) -> dict:
    if not configured(): return {"configured":False,"sent":0,"failed":0}
    rows=db.scalars(select(FoundryAssignmentOutbox).where(FoundryAssignmentOutbox.status=="pending").order_by(FoundryAssignmentOutbox.id).limit(limit)).all()
    sent=failed=0
    for row in rows:
        try:
            result=_request("POST","/api/v1/council/assignments",json.loads(row.payload_json))
            if result.get("assignment_ref") != row.assignment_ref: raise RuntimeError("Foundry did not confirm the assignment reference.")
            row.status="sent"; row.external_status=str(result.get("status") or "queued")[:32]; row.last_error=None; row.sent_at=datetime.now(timezone.utc); sent+=1
        except Exception as exc:
            row.attempts+=1; row.last_error=str(exc)[:1000]; failed+=1
        row.updated_at=datetime.now(timezone.utc); db.commit()
    return {"configured":True,"sent":sent,"failed":failed}

def _safe_refs(value) -> list[str]:
    if not isinstance(value,list): return []
    return [x.strip() for x in value[:30] if isinstance(x,str) and len(x.strip())<=500 and (x.strip().startswith("https://") or x.strip().startswith("foundry://"))]

def reconcile_foundry_events(db: Session, limit: int=100) -> dict:
    if not configured(): return {"configured":False,"received":0,"applied":0}
    cursor=db.get(FoundryIntegrationCursor,1)
    if cursor is None:
        cursor=FoundryIntegrationCursor(id=1,last_event_sequence=0); db.add(cursor); db.commit(); db.refresh(cursor)
    after=cursor.last_event_sequence
    path=f"/api/v1/council/events?after_id={after}&limit={max(1,min(250,limit))}"
    events=_request("GET",path).get("events",[])
    received=applied=0
    for event in events:
        if not isinstance(event,dict): continue
        seq=event.get("id"); event_id=str(event.get("event_id") or "")
        if not isinstance(seq,int) or seq<=cursor.last_event_sequence or not event_id: continue
        if db.scalar(select(FoundryIntegrationEvent.id).where(FoundryIntegrationEvent.event_id==event_id)) is not None:
            cursor.last_event_sequence=seq; continue
        ref=str(event.get("assignment_ref") or "")
        link=db.scalar(select(FoundryAssignmentOutbox).where(FoundryAssignmentOutbox.assignment_ref==ref))
        item=db.get(ResponsibilityRecord,link.responsibility_id) if link else None
        note=str(event.get("note") or "")[:3000]; refs=_safe_refs(event.get("evidence_refs"))
        payload={"note":note,"evidence_refs":refs,"foundry_created_at":event.get("created_at"),"status":event.get("status")}
        db.add(FoundryIntegrationEvent(event_id=event_id,event_sequence=seq,assignment_ref=ref,responsibility_id=item.id if item else None,responsibility_version=link.responsibility_version if link else None,event_type=str(event.get("event_type") or "")[:40],payload_json=json.dumps(payload,sort_keys=True)))
        received+=1
        if item and link and item.version==link.responsibility_version and item.status in OPEN:
            target=EVENT_STATUS.get(str(event.get("event_type") or ""))
            if target=="submitted":
                if refs:
                    item.status="submitted"; item.submission_note=note; item.progress_note=note; item.evidence_references=json.dumps(refs); item.updated_at=datetime.now(timezone.utc); applied+=1
            elif target:
                item.status=target; item.progress_note=note; item.updated_at=datetime.now(timezone.utc); applied+=1
        cursor.last_event_sequence=seq
    cursor.updated_at=datetime.now(timezone.utc); db.commit()
    return {"configured":True,"received":received,"applied":applied}

@router.get("/status")
def integration_status(db:Session=Depends(get_db), _:User=Depends(require_chairperson)):
    return {"configured":configured(),"foundry_api_base_url":settings.foundry_api_base_url or None,
      "pending_assignments":db.query(FoundryAssignmentOutbox).filter_by(status="pending").count(),
      "delivered_assignments":db.query(FoundryAssignmentOutbox).filter_by(status="sent").count(),
      "last_event_sequence":(db.get(FoundryIntegrationCursor,1).last_event_sequence if db.get(FoundryIntegrationCursor,1) else 0),
      "delivery_mode":"signed_service_to_service","acceptance_authority":"high_council_reviewer_or_chair","cloud_compute":False}

@router.post("/sync")
def sync_integration(db:Session=Depends(get_db), _:User=Depends(require_chairperson)):
    return {"assignment_delivery":dispatch_pending_assignments(db),"event_reconciliation":reconcile_foundry_events(db)}

@router.get("/responsibilities/{responsibility_id}")
def responsibility_link(responsibility_id:int, db:Session=Depends(get_db), user:User=Depends(get_current_user)):
    item=db.get(ResponsibilityRecord,responsibility_id)
    if item is None: raise HTTPException(404,"Responsibility not found.")
    if user.id not in {item.assignee_user_id,item.accountable_owner_user_id,item.reviewer_user_id}: raise HTTPException(403,"This responsibility is outside your recorded assignment.")
    link=db.scalar(select(FoundryAssignmentOutbox).where(FoundryAssignmentOutbox.responsibility_id==item.id,FoundryAssignmentOutbox.responsibility_version==item.version))
    if link is None: return {"linked":False,"message":"Foundry delivery is created after the assignee accepts the approved responsibility."}
    return {"linked":True,"assignment_ref":link.assignment_ref,"delivery_status":link.status,"foundry_status":link.external_status,"attempts":link.attempts,"last_error":link.last_error,"sent_at":link.sent_at.isoformat() if link.sent_at else None}
