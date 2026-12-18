from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database import get_session
from app.images import delete_uploaded_image
from app.models import (
    Place,
    PlaceCategory,
    PlaceCreate,
    PlacePublic,
    PlaceUpdate,
    check_osm_pair,
)
from app.security import require_admin

router = APIRouter(prefix="/places", tags=["Yerler"])

# Her endpoint'e otomatik olarak bir veritabanı oturumu verir
SessionDep = Annotated[Session, Depends(get_session)]


def _get_or_404(session: Session, place_id: int) -> Place:
    place = session.get(Place, place_id)
    if place is None:
        raise HTTPException(status_code=404, detail=f"Yer bulunamadı (id={place_id})")
    return place


def _save(session: Session, place: Place) -> Place:
    session.add(place)
    try:
        session.commit()
    except IntegrityError:
        # (osm_type, osm_id) çifti unique olduğu için aynı OSM kaydı ikinci kez eklenemez
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Bu OSM kaydı zaten ekli ({place.osm_type.value}/{place.osm_id})",
        )
    session.refresh(place)
    return place


@router.get("", response_model=list[PlacePublic], summary="Yerleri listele")
def list_places(
    session: SessionDep,
    category: PlaceCategory | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    statement = select(Place)
    if category is not None:
        statement = statement.where(Place.category == category)
    statement = statement.order_by(Place.id).offset(offset).limit(limit)
    return session.exec(statement).all()


@router.get("/{place_id}", response_model=PlacePublic, summary="Yer detayı")
def get_place(place_id: int, session: SessionDep):
    return _get_or_404(session, place_id)


@router.post(
    "",
    response_model=PlacePublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
    summary="Yer ekle (admin)",
)
def create_place(data: PlaceCreate, session: SessionDep):
    return _save(session, Place.model_validate(data))


@router.patch(
    "/{place_id}",
    response_model=PlacePublic,
    dependencies=[Depends(require_admin)],
    summary="Yeri güncelle (admin)",
)
def update_place(place_id: int, data: PlaceUpdate, session: SessionDep):
    place = _get_or_404(session, place_id)
    # exclude_unset: sadece istekte gerçekten gönderilen alanları değiştir
    changes = data.model_dump(exclude_unset=True)
    try:
        check_osm_pair(
            changes.get("osm_type", place.osm_type), changes.get("osm_id", place.osm_id)
        )
    except ValueError as err:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(err))
    place.sqlmodel_update(changes)
    return _save(session, place)


@router.delete(
    "/{place_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
    summary="Yeri sil (admin)",
)
def delete_place(place_id: int, session: SessionDep):
    place = _get_or_404(session, place_id)
    delete_uploaded_image(place.image_url)  # yüklediğimiz fotoğraf diskte kalmasın
    session.delete(place)
    session.commit()
