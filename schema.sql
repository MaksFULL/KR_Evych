CREATE TABLE IF NOT EXISTS lots (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 80),
    place TEXT NOT NULL CHECK(place IN ('Холодильник','Морозильник','Комора')),
    qty INTEGER NOT NULL CHECK(qty BETWEEN 1 AND 99999),
    unit TEXT NOT NULL CHECK(unit IN ('шт.','г','мл')),
    kind TEXT NOT NULL CHECK(kind IN ('use','best')),
    due TEXT NOT NULL CHECK(length(due)=10),
    lead INTEGER NOT NULL CHECK(lead BETWEEN 0 AND 30),
    state TEXT NOT NULL DEFAULT 'active'
        CHECK(state IN ('active','used','waste')),
    rev INTEGER NOT NULL DEFAULT 1 CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS by_due ON lots(state, due, id);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    lot_id INTEGER NOT NULL REFERENCES lots(id),
    rev INTEGER NOT NULL,
    action TEXT NOT NULL CHECK(action IN
        ('add','edit','used','waste','restore')),
    snapshot TEXT NOT NULL,
    stamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(lot_id, rev)
);
