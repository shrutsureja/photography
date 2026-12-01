"""The only place that wires adapters to services."""

from dataclasses import dataclass

from photo_api.adapters.face.fake import FakeFaceEngine
from photo_api.adapters.face.insightface import InsightFaceEngine
from photo_api.adapters.storage.s3_compatible import S3CompatibleStorage
from photo_api.core.clock import Clock, SystemClock
from photo_api.core.jobs import JobKind
from photo_api.core.photo_urls import PhotoUrls
from photo_api.core.ports import FaceEngine, Storage
from photo_api.core.rate_limit import RateLimiter
from photo_api.core.readiness import Readiness
from photo_api.core.security import SecretHasher
from photo_api.db.database import Database
from photo_api.db.rate_limit_store import PostgresRateLimitStore
from photo_api.features.analytics.repository import AnalyticsRepository
from photo_api.features.analytics.service import AnalyticsService
from photo_api.features.auth.repository import AuthRepository
from photo_api.features.auth.service import AuthService
from photo_api.features.downloads.files import SessionDownloads
from photo_api.features.downloads.repository import DownloadRepository
from photo_api.features.downloads.service import DownloadsService
from photo_api.features.events.admin import EventAdminService
from photo_api.features.events.admin_repository import EventAdminRepository
from photo_api.features.events.repository import EventRepository
from photo_api.features.events.service import EventsService
from photo_api.features.gallery.repository import GalleryRepository
from photo_api.features.gallery.service import GalleryService
from photo_api.features.guests.repository import GuestRepository
from photo_api.features.guests.service import GuestsService
from photo_api.features.ops.repository import OpsRepository
from photo_api.features.ops.service import OpsService
from photo_api.features.photos.ingest import Ingest
from photo_api.features.photos.processing_repository import ProcessingRepository
from photo_api.features.photos.repository import PhotoRepository
from photo_api.features.photos.service import PhotosService
from photo_api.features.search.repository import SearchRepository
from photo_api.features.search.service import SearchService
from photo_api.settings import FaceEngineName, Settings
from photo_api.worker.build_zip import ZipBuilder
from photo_api.worker.loop import Worker
from photo_api.worker.process_photo import PhotoProcessor
from photo_api.worker.repository import JobRepository


@dataclass(frozen=True)
class Container:
    settings: Settings
    clock: Clock
    db: Database
    storage: Storage
    face_engine: FaceEngine
    readiness: Readiness
    auth: AuthService
    events: EventsService
    event_admin: EventAdminService
    photos: PhotosService
    ingest: Ingest
    jobs: JobRepository
    processor: PhotoProcessor
    worker: Worker
    guests: GuestsService
    gallery: GalleryService
    search: SearchService
    analytics: AnalyticsService
    ops: OpsService
    downloads: DownloadsService
    zip_builder: ZipBuilder

    def close(self) -> None:
        self.db.close()


def build_storage(settings: Settings) -> Storage:
    key_id, secret = settings.storage_access_key_id, settings.storage_secret_access_key
    return S3CompatibleStorage(
        bucket=settings.storage_bucket,
        region=settings.storage_region,
        endpoint_url=settings.storage_endpoint_url,
        public_endpoint_url=settings.storage_public_endpoint_url,
        access_key_id=key_id.get_secret_value() if key_id else None,
        secret_access_key=secret.get_secret_value() if secret else None,
        force_path_style=settings.storage_force_path_style,
    )


def build_face_engine(settings: Settings) -> FaceEngine:
    """The model itself loads on first use, never here."""
    if settings.face_engine is FaceEngineName.FAKE:
        return FakeFaceEngine()
    return InsightFaceEngine(
        model_name=settings.face_model,
        provider=settings.face_provider,
        max_image_side=settings.max_image_side,
        det_size=settings.det_size,
    )


def build_container(
    settings: Settings,
    *,
    clock: Clock | None = None,
    storage: Storage | None = None,
    face_engine: FaceEngine | None = None,
) -> Container:
    """Builds everything without connecting to anything."""
    clock = clock or SystemClock()
    storage = storage or build_storage(settings)
    engine = face_engine or build_face_engine(settings)
    db = Database(settings.database_url.get_secret_value(), pooled=settings.database_pooled)
    hasher = SecretHasher()
    limiter = RateLimiter(PostgresRateLimitStore(db), clock)
    urls = PhotoUrls(storage, clock)
    jobs = JobRepository(db)

    events = EventsService(EventRepository(db), db, hasher, settings.public_base_url)
    analytics = AnalyticsService(AnalyticsRepository(db), events)
    photos = PhotosService(PhotoRepository(db), events, jobs, storage, urls, db, clock)
    processor = PhotoProcessor(
        ProcessingRepository(db), jobs, storage, engine, db, decode_side=settings.max_image_side
    )
    gallery = GalleryService(GalleryRepository(db), analytics, storage, urls, clock)
    search = SearchService(
        SearchRepository(db), engine, gallery, analytics, db, decode_side=settings.max_image_side
    )
    download_repository = DownloadRepository(db)
    guests = GuestsService(
        GuestRepository(db),
        events,
        analytics,
        search,
        SessionDownloads(download_repository),
        hasher,
        limiter,
        db,
        clock,
        urls,
    )
    downloads = DownloadsService(download_repository, gallery, search, analytics, jobs, storage, db, clock)
    zip_builder = ZipBuilder(
        download_repository, downloads, jobs, guests, gallery, analytics, storage, db, clock
    )
    worker = Worker(
        jobs,
        {JobKind.PROCESS_PHOTO: processor.run, JobKind.BUILD_ZIP: zip_builder.run},
        clean_up=downloads.clean_up,
        zip_concurrency=settings.zip_concurrency,
    )
    return Container(
        settings=settings,
        clock=clock,
        db=db,
        storage=storage,
        face_engine=engine,
        readiness=Readiness(db.ping, storage),
        auth=AuthService(AuthRepository(db), hasher, limiter, clock),
        events=events,
        event_admin=EventAdminService(EventAdminRepository(db), db, clock),
        photos=photos,
        ingest=Ingest(photos, storage),
        jobs=jobs,
        processor=processor,
        worker=worker,
        guests=guests,
        gallery=gallery,
        search=search,
        analytics=analytics,
        ops=OpsService(OpsRepository(db)),
        downloads=downloads,
        zip_builder=zip_builder,
    )
