from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base



class Shelter(Base):
    __tablename__ = "shelter"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    city: Mapped[str] = mapped_column(String(100), index=True)
    address: Mapped[str] = mapped_column(String(255))

    pets: Mapped[list["Pet"]] = relationship(back_populates="shelter")


class AnimalType(Base):
    __tablename__ = "animal_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(30), unique=True, index=True)

    pets: Mapped[list["Pet"]] = relationship(back_populates="animal_type")


class Pet(Base):
    __tablename__ = "pets"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    is_available: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
    )

    animal_type_id: Mapped[int] = mapped_column(
        ForeignKey("animal_types.id", ondelete="RESTRICT"),
        index=True,
    )
    animal_type: Mapped["AnimalType"] = relationship(back_populates="pets")

    shelter_id: Mapped[int] = mapped_column(
        ForeignKey("shelter.id", ondelete="RESTRICT"),
        index=True,
    )
    shelter: Mapped["Shelter"] = relationship(back_populates="pets")

    applications: Mapped[list["Application"]] = relationship(
        back_populates="pet"
    )
    photos: Mapped[list["PetPhoto"]] = relationship(
        back_populates="pet",
        order_by="PetPhoto.position",
        cascade="all, delete-orphan",
    )


class PetPhoto(Base):
    __tablename__ = "pet_photos"

    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(
        ForeignKey("pets.id", ondelete="CASCADE"),
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, default=0)
    local_path: Mapped[str | None] = mapped_column(String(500))
    telegram_file_id: Mapped[str | None] = mapped_column(String(200))

    pet: Mapped["Pet"] = relationship(back_populates="photos")


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    telegram_username: Mapped[str | None] = mapped_column(String(100))
    pet_id: Mapped[int] = mapped_column(
        ForeignKey("pets.id", ondelete="RESTRICT"),
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )
    comment: Mapped[str | None] = mapped_column(String(500))

    pet: Mapped["Pet"] = relationship(back_populates="applications")

class Admin(Base):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(primary_key=True)

    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        unique=True,
        index=True,
    )
