-- The event's chosen cover photo. The composite key keeps it inside the event; SET NULL on one column only,
-- so deleting the photo clears the choice and leaves the event's own id alone. Visibility is checked on read.
ALTER TABLE events ADD COLUMN cover_photo_id uuid;
ALTER TABLE events ADD CONSTRAINT events_cover_photo_fk
    FOREIGN KEY (cover_photo_id, id) REFERENCES photos (id, event_id) ON DELETE SET NULL (cover_photo_id);
CREATE INDEX events_cover_photo_idx ON events (cover_photo_id, id);
