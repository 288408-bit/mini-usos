# walidacja danych, błąd = 422
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints

# ocena 2.0-5.0, jedna cyfra po przecinku
GradeValue = Annotated[Decimal, Field(ge=2, le=5, max_digits=2, decimal_places=1)]
# waga > 0
Weight = Annotated[Decimal, Field(gt=0, lt=100, max_digits=4, decimal_places=2)]


# obcina spacje, pusty tekst nie przejdzie
Str20 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
Str50 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Str100 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Comment = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
AlbumNumber = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{1,10}$")]


class GradeCreate(BaseModel):
    enrollment_id: int
    subject_category_id: int
    value: GradeValue
    comment: Comment | None = None


class GradeUpdate(BaseModel):
    value: GradeValue | None = None
    subject_category_id: int | None = None
    comment: Comment | None = None  # "" = usuń komentarz


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=100)
    first_name: Str50
    last_name: Str50
    role: Literal["admin", "teacher", "student"]
    album_number: AlbumNumber | None = None  # tylko cyfry, wymagany dla studenta


class UserUpdate(BaseModel):
    first_name: Str50 | None = None
    last_name: Str50 | None = None
    is_active: bool | None = None
    password: str | None = Field(None, min_length=8, max_length=100)


class SubjectCreate(BaseModel):
    code: Str20
    name: Str100


class UserRef(BaseModel):
    user_id: int


class CategoryCreate(BaseModel):
    name: Str50
    default_weight: Weight


class CategoryUpdate(BaseModel):
    name: Str50 | None = None
    default_weight: Weight | None = None


class SubjectCategoryCreate(BaseModel):
    category_id: int
    weight: Weight | None = None  # brak = domyślna waga


class SubjectCategoryUpdate(BaseModel):
    weight: Weight
