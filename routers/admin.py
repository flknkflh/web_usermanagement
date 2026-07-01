# ============================================================
# routers/admin.py
# Router untuk halaman admin: manajemen akun user.
# ============================================================

import os
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import User

router = APIRouter()
templates = Jinja2Templates(directory="templates")

UPLOAD_DIR = "static/uploads"


def get_current_admin(request: Request, db: Session) -> User:
    user_id = request.cookies.get("user_id")
    if not user_id:
        raise HTTPException(status_code=403, detail="Silakan login sebagai admin.")

    try:
        user_id = int(user_id)
    except ValueError:
        raise HTTPException(status_code=403, detail="Session tidak valid.")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or user.role != "admin":
        raise HTTPException(status_code=403, detail="Akses hanya untuk admin.")

    return user


@router.get("/admin/users", response_class=HTMLResponse)
def users_page(request: Request, db: Session = Depends(get_db)):
    admin = get_current_admin(request, db)
    users = db.query(User).order_by(User.id.asc()).all()

    return templates.TemplateResponse(request, "admin_users.html", {
        "admin": admin,
        "users": users,
    })


@router.post("/admin/users/create")
def create_user(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    full_name: str = Form(""),
    role: str = Form("user"),
    db: Session = Depends(get_db),
):
    admin = get_current_admin(request, db)
    role = role if role in ["admin", "user"] else "user"

    new_user = User(
        username=username,
        email=email,
        password=password,
        full_name=full_name,
        role=role,
    )

    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        users = db.query(User).order_by(User.id.asc()).all()
        return templates.TemplateResponse(request, "admin_users.html", {
            "admin": admin,
            "users": users,
            "error": "Username atau email sudah digunakan.",
        })

    return RedirectResponse(url="/admin/users?created=1", status_code=303)


@router.post("/admin/users/{user_id}/update")
def update_user(
    user_id: int,
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    full_name: str = Form(""),
    password: str = Form(""),
    role: str = Form("user"),
    db: Session = Depends(get_db),
):
    admin = get_current_admin(request, db)
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User tidak ditemukan")

    role = role if role in ["admin", "user"] else "user"
    if user.id == admin.id and role != "admin":
        users = db.query(User).order_by(User.id.asc()).all()
        return templates.TemplateResponse(request, "admin_users.html", {
            "admin": admin,
            "users": users,
            "error": "Role akun admin yang sedang login tidak boleh diturunkan.",
        })

    user.username = username
    user.email = email
    user.full_name = full_name
    user.role = role
    if password:
        user.password = password

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        users = db.query(User).order_by(User.id.asc()).all()
        return templates.TemplateResponse(request, "admin_users.html", {
            "admin": admin,
            "users": users,
            "error": "Username atau email sudah digunakan.",
        })

    return RedirectResponse(url="/admin/users?updated=1", status_code=303)


@router.post("/admin/users/{user_id}/delete")
def delete_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    admin = get_current_admin(request, db)
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User tidak ditemukan")

    if user.id == admin.id:
        users = db.query(User).order_by(User.id.asc()).all()
        return templates.TemplateResponse(request, "admin_users.html", {
            "admin": admin,
            "users": users,
            "error": "Akun admin yang sedang login tidak boleh dihapus.",
        })

    if user.photo:
        photo_path = os.path.join(UPLOAD_DIR, user.photo)
        if os.path.exists(photo_path):
            os.remove(photo_path)

    db.delete(user)
    db.commit()

    return RedirectResponse(url="/admin/users?deleted=1", status_code=303)
