"""Member-list sync: lets the website check that a student really is in a Telegram group."""

from __future__ import annotations

from typing import Any

from telethon.errors import FloodWaitError, RPCError

from placement_tracker.log import err_name, log


async def sync_members(client: Any, db: Any, hours: int) -> None:
    for g in db.groups_needing_member_sync(hours):
        gid, slug = int(g["id"]), g["slug"]
        try:
            entity = await client.get_input_entity(gid)
            ids = [u.id async for u in client.iter_participants(entity)]
        except FloodWaitError as e:
            log.warning("member sync stopped: FloodWait %ss", e.seconds)
            return
        except RPCError as e:  # channels / groups that hide members from non-admins
            db.set_members_visible(gid, False)
            log.warning("group=%s members not visible (%s)", slug, err_name(e))
            continue
        except Exception as e:
            log.error("group=%s member sync failed: %s", slug, err_name(e))
            continue
        removed = db.replace_group_members(gid, ids)
        log.info("group=%s members=%d removed_subscriptions=%d", slug, len(ids), removed)
