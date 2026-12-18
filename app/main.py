from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import create_token, get_current_user, verify_password
from .database import get_db
from .db_setup import init_db
from .models import Role, User
from .routers import admin, student, teacher

init_db()  # tabele, indeksy, triggery

app = FastAPI(
    title="Mini-USOS API",
    version="1.0",
    description="Backend systemu ocen (Bazy Danych, PWr). "
                "Zaloguj się przyciskiem **Authorize** (email jako username, hasło `haslo123`).",
    openapi_tags=[
        {"name": "auth", "description": "Logowanie (H.1)"},
        {"name": "student", "description": "Panel studenta (H.2, H.6)"},
        {"name": "teacher", "description": "Panel nauczyciela (H.3, H.5)"},
        {"name": "admin", "description": "Panel administratora (H.4, H.7), raporty, audyt"},
    ],
)

# cors dla frontendu
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])

# kody błędów postgresa
DB_ERRORS = {
    "23505": "Taki rekord już istnieje (duplikat)",
    "23503": "Operacja niemożliwa: rekord jest powiązany z innymi danymi",
    "23502": "Brak wymaganej wartości",
}


@app.exception_handler(IntegrityError)
async def integrity_handler(request: Request, exc: IntegrityError):
    # błąd bazy -> 409, tekst z triggera przekazujemy dalej
    code = getattr(exc.orig, "pgcode", None)
    if code == "23514":
        detail = exc.orig.diag.message_primary
    else:
        detail = DB_ERRORS.get(code, "Naruszenie ograniczeń bazy danych")
    return JSONResponse(status_code=409, content={"detail": detail})


app.include_router(student.router)
app.include_router(teacher.router)
app.include_router(admin.router)


@app.get("/health", tags=["auth"], summary="Czy API działa")
def health():
    return {"status": "ok"}


@app.post("/auth/login", tags=["auth"], summary="Logowanie (TR1)")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """username to email"""
    user = db.query(User).filter(User.email == form.username).first()
    if not user or not user.is_active or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Zły email lub hasło")
    role = db.get(Role, user.role_id)
    return {
        "access_token": create_token(user, role.name),
        "token_type": "bearer",
        "role": role.name,
        "user": {"id": user.id, "first_name": user.first_name, "last_name": user.last_name},
    }


@app.get("/auth/me", tags=["auth"], summary="Dane zalogowanego użytkownika")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"id": user.id, "email": user.email, "first_name": user.first_name,
            "last_name": user.last_name, "role": db.get(Role, user.role_id).name}
