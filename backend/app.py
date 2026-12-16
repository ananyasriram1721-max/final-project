import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    create_engine,
    inspect,
    text,
)
from sqlalchemy.orm import Session, declarative_base, sessionmaker

IS_VERCEL = os.getenv("VERCEL") == "1"
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:////tmp/sensor.db" if IS_VERCEL else "sqlite:///./sensor.db",
)
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgresql://", "postgresql+psycopg2://", 1
    )
elif DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://", "postgresql+psycopg2://", 1
    )
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class SensorData(Base):
    __tablename__ = "sensor_data"

    id = Column(Integer, primary_key=True, index=True)
    temperature = Column(Float, nullable=False)
    humidity = Column(Float, nullable=False)
    predicted_temperature = Column(Float, nullable=True)
    ir_detected = Column(Boolean, nullable=False, default=False)
    pir_detected = Column(Boolean, nullable=False, default=False)
    timestamp = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class SensorDataCreate(BaseModel):
    temperature: float = Field(ge=-50, le=100)
    humidity: float = Field(ge=0, le=100)
    predicted_temperature: float | None = Field(default=None, ge=-50, le=100)
    ir_detected: bool = False
    pir_detected: bool = False


class SensorDataResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    temperature: float
    humidity: float
    predicted_temperature: float | None
    ir_detected: bool
    pir_detected: bool
    timestamp: datetime


def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)
    if engine.dialect.name != "sqlite":
        return

    existing_columns = {
        column["name"] for column in inspect(engine).get_columns("sensor_data")
    }
    migrations = {
        "predicted_temperature": (
            "ALTER TABLE sensor_data ADD COLUMN predicted_temperature FLOAT"
        ),
        "ir_detected": (
            "ALTER TABLE sensor_data "
            "ADD COLUMN ir_detected BOOLEAN NOT NULL DEFAULT 0"
        ),
        "pir_detected": (
            "ALTER TABLE sensor_data "
            "ADD COLUMN pir_detected BOOLEAN NOT NULL DEFAULT 0"
        ),
    }

    with engine.begin() as connection:
        for column, statement in migrations.items():
            if column not in existing_columns:
                connection.execute(text(statement))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database()
    yield


allowed_origins = [
    "http://localhost:3000",
    "http://localhost:5173",
    "https://ananyasriram1721-max.github.io",
    "https://final-project-mauve-ten.vercel.app",
]
frontend_url = os.getenv("FRONTEND_URL")
if frontend_url:
    allowed_origins.extend(
        origin.strip() for origin in frontend_url.split(",") if origin.strip()
    )

app = FastAPI(title="Sensor API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"status": "ok"}


@app.get("/api/v1/health")
def health():
    return {"status": "ok"}


@app.post(
    "/api/v1/sensors",
    response_model=SensorDataResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_sensor(sensor: SensorDataCreate, db: Session = Depends(get_db)):
    row = SensorData(**sensor.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@app.get("/api/v1/sensors", response_model=list[SensorDataResponse])
def list_sensors(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return (
        db.query(SensorData)
        .order_by(SensorData.timestamp.desc(), SensorData.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@app.get("/api/v1/sensors/{sensor_id}", response_model=SensorDataResponse)
def get_sensor(sensor_id: int, db: Session = Depends(get_db)):
    sensor = db.get(SensorData, sensor_id)
    if sensor is None:
        raise HTTPException(status_code=404, detail="Sensor data not found")
    return sensor


@app.delete("/api/v1/sensors/{sensor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sensor(sensor_id: int, db: Session = Depends(get_db)):
    sensor = db.get(SensorData, sensor_id)
    if sensor is None:
        raise HTTPException(status_code=404, detail="Sensor data not found")
    db.delete(sensor)
    db.commit()
    return None

