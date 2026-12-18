# created_by/updated_by + id usera dla triggera audytu
# zapis do audit_log robi trigger w bazie
from sqlalchemy import text
from sqlalchemy.orm import Session


def set_audit_user(db: Session, uid: int):
    # id usera dla triggera, działa do końca transakcji
    db.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(uid)})


def add_row(db: Session, obj, uid: int):
    set_audit_user(db, uid)
    obj.created_by = uid
    obj.updated_by = uid
    db.add(obj)
    db.flush()  # żeby od razu mieć id
    return obj


def save_change(db: Session, obj, uid: int):
    set_audit_user(db, uid)
    obj.updated_by = uid
    db.flush()


def remove_row(db: Session, obj, uid: int):
    set_audit_user(db, uid)
    db.delete(obj)
    db.flush()
