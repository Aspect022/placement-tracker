"""Parse step: stored messages -> posts, with linking and duplicates (in-memory store)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from placement_tracker.process import process_pending

T0 = datetime(2026, 12, 1, 4, 30, tzinfo=UTC)


class FakePostStore:
    def __init__(self, messages):
        self.messages = {
            (m["group_id"], m["message_id"]): {"parse_status": "pending", **m} for m in messages
        }
        self.files: dict[tuple[int, int], list[dict]] = {}
        self.posts: dict[tuple[int, int], dict] = {}
        self._next = 1

    def pending_messages(self, limit):
        rows = [m for m in self.messages.values() if m["parse_status"] == "pending"]
        return sorted(rows, key=lambda m: m["posted_at"])[:limit]

    def attachments_for(self, keys):
        return {k: self.files[k] for k in keys if k in self.files}

    def known_companies(self):
        return sorted({p["company"] for p in self.posts.values() if p.get("company")})

    def recent_opportunities(self, since_iso):
        return [dict(p) for p in self.posts.values() if p["kind"] == "opportunity"]

    def post_id_for(self, gid, mid):
        p = self.posts.get((gid, mid))
        return p["id"] if p else None

    def upsert_post(self, row):
        key = (row["group_id"], row["message_id"])
        pid = self.posts[key]["id"] if key in self.posts else self._next
        if key not in self.posts:
            self._next += 1
        self.posts[key] = {**row, "id": pid}
        return pid

    def delete_post(self, gid, mid):
        self.posts.pop((gid, mid), None)

    def set_parse_status(self, gid, mid, status):
        self.messages[(gid, mid)]["parse_status"] = status

    def departments(self):
        return {}

    def extend_deadline(self, post_id, deadline_iso):
        for p in self.posts.values():
            if p["id"] == post_id and (p["deadline"] is None or p["deadline"] < deadline_iso):
                p["deadline"] = deadline_iso


def msg(gid, mid, text, minutes=0, **kw):
    return {
        "group_id": gid,
        "message_id": mid,
        "text": text,
        "links": kw.pop("links", []),
        "posted_at": (T0 + timedelta(minutes=minutes)).isoformat(),
        "reply_to_msg_id": None,
        **kw,
    }


DRIVE = "Company: Nimbus Analytics\nRole: SDE\nCTC: 8 LPA\nEligibility: CSE, ISE\nApply by 5th Dec"
FORM = [{"url": "https://forms.gle/syn1", "text": "x", "source": "entity"}]


def test_update_links_to_drive_by_company():
    store = FakePostStore(
        [
            msg(-1, 10, DRIVE, links=FORM),
            msg(
                -1,
                11,
                "Reminder: Nimbus Analytics registration deadline extended till 8th Dec",
                minutes=60,
            ),
        ]
    )
    stats = process_pending(store)
    assert stats.parsed == 2
    drive, update = store.posts[(-1, 10)], store.posts[(-1, 11)]
    assert drive["kind"] == "opportunity" and update["kind"] == "update"
    assert update["parent_post_id"] == drive["id"]
    assert store.messages[(-1, 11)]["parse_status"] == "parsed"


def test_extended_deadline_moves_the_drive_deadline():
    store = FakePostStore(
        [
            msg(-1, 10, DRIVE, links=FORM),
            msg(
                -1,
                11,
                "Deadline extended! Nimbus Analytics registration open till 8th Dec 2026",
                minutes=60,
            ),
        ]
    )
    process_pending(store)
    assert store.posts[(-1, 10)]["deadline"].startswith("2026-12-08T23:59")


def test_reply_to_wins_over_company_match():
    store = FakePostStore(
        [
            msg(-1, 10, DRIVE, links=FORM),
            msg(
                -1,
                20,
                "Company: Other Corp\nRole: QA\nApply by 6th Dec",
                minutes=5,
                links=[{"url": "https://forms.gle/syn2", "text": "x", "source": "entity"}],
            ),
            msg(
                -1,
                21,
                "Venue changed to Hall B, reporting time 9 AM",
                minutes=30,
                reply_to_msg_id=10,
            ),
        ]
    )
    process_pending(store)
    assert store.posts[(-1, 21)]["parent_post_id"] == store.posts[(-1, 10)]["id"]


def test_same_drive_in_two_groups_is_duplicate():
    store = FakePostStore(
        [
            msg(-1, 10, DRIVE, links=FORM),
            msg(-2, 99, DRIVE, minutes=120, links=FORM),
        ]
    )
    process_pending(store)
    assert store.posts[(-2, 99)]["duplicate_of"] == store.posts[(-1, 10)]["id"]
    assert store.posts[(-1, 10)]["duplicate_of"] is None


def test_noise_is_skipped_and_has_no_post():
    store = FakePostStore([msg(-1, 5, "ok thanks")])
    stats = process_pending(store)
    assert stats.noise == 1
    assert (-1, 5) not in store.posts
    assert store.messages[(-1, 5)]["parse_status"] == "skipped"


def test_result_uses_attachment_and_known_company():
    store = FakePostStore(
        [
            msg(-1, 10, DRIVE, links=FORM),
            msg(-1, 30, "Shortlisted students for Nimbus Analytics online test", minutes=600),
        ]
    )
    store.files[(-1, 30)] = [{"file_name": "nimbus_oa.xlsx", "kind": "sheet"}]
    process_pending(store)
    r = store.posts[(-1, 30)]
    assert r["kind"] == "result"
    assert r["round_label"] == "Online test"
    assert r["parent_post_id"] == store.posts[(-1, 10)]["id"]
