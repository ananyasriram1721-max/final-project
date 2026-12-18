import hmac
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    LargeBinary,
    String,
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
CAMERA_UPLOAD_TOKEN = os.getenv("CAMERA_UPLOAD_TOKEN", "")
MAX_CAMERA_IMAGE_BYTES = 2 * 1024 * 1024
logger = logging.getLogger(__name__)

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


class CameraCapture(Base):
    __tablename__ = "camera_captures"

    id = Column(String(36), primary_key=True)
    image = Column(LargeBinary, nullable=False)
    size_bytes = Column(Integer, nullable=False)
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


class CameraCaptureResponse(BaseModel):
    capture_id: UUID
    image_url: str
    size_bytes: int


class CameraCaptureSummary(BaseModel):
    capture_id: UUID
    image_url: str
    size_bytes: int
    timestamp: datetime


def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)
    existing_columns = {
        column["name"] for column in inspect(engine).get_columns("sensor_data")
    }
    boolean_default = "0" if engine.dialect.name == "sqlite" else "FALSE"
    migrations = {
        "predicted_temperature": (
            "ALTER TABLE sensor_data ADD COLUMN predicted_temperature FLOAT"
        ),
        "ir_detected": (
            "ALTER TABLE sensor_data "
            f"ADD COLUMN ir_detected BOOLEAN NOT NULL DEFAULT {boolean_default}"
        ),
        "pir_detected": (
            "ALTER TABLE sensor_data "
            f"ADD COLUMN pir_detected BOOLEAN NOT NULL DEFAULT {boolean_default}"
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


@app.post(
    "/api/v1/camera/captures",
    response_model=CameraCaptureResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_camera_capture(
    request: Request, db: Session = Depends(get_db)
):
    if not CAMERA_UPLOAD_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Camera uploads are not configured",
        )
    provided_token = request.headers.get("x-camera-token", "")
    if not hmac.compare_digest(provided_token, CAMERA_UPLOAD_TOKEN):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid camera upload token",
        )

    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip()
    if content_type.lower() != "image/jpeg":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Content-Type must be image/jpeg",
        )

    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            declared_size = int(content_length)
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Content-Length header",
            ) from error
        if declared_size > MAX_CAMERA_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Image exceeds the 2 MiB limit",
            )

    chunks = []
    image_size = 0
    async for chunk in request.stream():
        image_size += len(chunk)
        if image_size > MAX_CAMERA_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Image exceeds the 2 MiB limit",
            )
        chunks.append(chunk)

    image = b"".join(chunks)
    if (
        len(image) < 4
        or not image.startswith(b"\xff\xd8")
        or not image.endswith(b"\xff\xd9")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="JPEG start or end marker is missing",
        )

    capture_id = uuid4()
    try:
        db.add(
            CameraCapture(id=str(capture_id), image=image, size_bytes=image_size)
        )
        db.commit()
    except Exception as error:
        db.rollback()
        logger.exception("Could not save camera image")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save camera image",
        ) from error

    return CameraCaptureResponse(
        capture_id=capture_id,
        image_url=f"/api/v1/camera/captures/{capture_id}",
        size_bytes=image_size,
    )


@app.get(
    "/api/v1/camera/captures",
    response_model=list[CameraCaptureSummary],
)
def list_camera_captures(
    limit: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(
            CameraCapture.id, CameraCapture.size_bytes, CameraCapture.timestamp
        )
        .order_by(CameraCapture.timestamp.desc())
        .limit(limit)
        .all()
    )
    return [
        CameraCaptureSummary(
            capture_id=row.id,
            image_url=f"/api/v1/camera/captures/{row.id}",
            size_bytes=row.size_bytes,
            timestamp=row.timestamp,
        )
        for row in rows
    ]


@app.get("/api/v1/camera/captures/{capture_id}")
def get_camera_capture(capture_id: UUID, db: Session = Depends(get_db)):
    capture = db.get(CameraCapture, str(capture_id))
    if capture is None:
        raise HTTPException(status_code=404, detail="Camera capture not found")
    return Response(content=capture.image, media_type="image/jpeg")
