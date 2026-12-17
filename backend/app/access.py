"""Нэг хэлтсийн мэдээлэлд хязгаарлагдсан бүртгэлүүд. Жагсаалтад байхгүй хэрэглэгч бүх хэлтсийг харна."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ArcgisDashboard, Dataset, Department, UserSession
from .services import arcgis

# Нэвтрэх нэр (жижиг үсгээр) → харах хэлтсийн код
DEPARTMENT_ONLY = {"boh_emc": "BOH"}

OPEN_PATHS = {"/api/auth/me", "/api/arcgis/status", "/api/departments", "/api/dashboards"}  # жагсаалтыг router шүүнэ


def department_of(user: UserSession) -> str | None:
    """Хязгаарлагдсан бүртгэлийн хэлтсийн код. None — хязгааргүй."""
    return DEPARTMENT_ONLY.get(user.username.lower())


def _has_dashboard(db: Session, code: str, condition) -> bool:
    return db.scalar(select(ArcgisDashboard.id).join(Department).where(Department.code == code, condition).limit(1)) is not None


def allowed(db: Session, user: UserSession, method: str, path: str) -> bool:
    """Хязгаарлагдсан бүртгэлд зөвхөн доор заасан зам нээлттэй: шинээр нэмэгдсэн API анхнаасаа хаалттай байна."""
    code = department_of(user)
    if code is None or path in OPEN_PATHS:
        return True
    match path.strip("/").split("/"):
        case ["api", "departments", dep, *rest]:
            # Өөр хэлтсийн самбарыг өөрийн хэлтэст нэмж хязгаарыг тойрохгүй
            return dep.upper() == code and not (method == "POST" and rest == ["dashboards"])
        case ["api", "dashboards", row_id] if row_id.isdecimal():
            return _has_dashboard(db, code, ArcgisDashboard.id == int(row_id))
        case ["api", "arcgis", "dashboards", item_id, *_]:
            return _has_dashboard(db, code, ArcgisDashboard.item_id == item_id)
        case ["api", "arcgis", "webmaps", _, "layers"]:
            return True  # webmap_allowed router дотор шалгана: ArcGIS руу хандах тул thread хэрэгтэй
        case ["api", "datasets", dataset_id, *_] if dataset_id.isdecimal():
            ds = db.get(Dataset, int(dataset_id))
            return ds is None or ds.department.code == code
    return False


def webmap_allowed(db: Session, user: UserSession, webmap_id: str) -> bool:
    """Зураг нь хэлтсийн аль нэг самбарт хэрэглэгдсэн эсэх."""
    code = department_of(user)
    if code is None:
        return True
    items = db.scalars(select(ArcgisDashboard.item_id).join(Department).where(Department.code == code)).all()
    return arcgis.webmap_used(items, webmap_id)
