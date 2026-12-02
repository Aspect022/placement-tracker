import pytest

from placement_tracker.__main__ import build_parser


def test_add_group_args():
    args = build_parser().parse_args(
        ["add-group", "-1001234567890", "--slug", "placement-cell", "--no-membership-check"]
    )
    assert args.command == "add-group"
    assert args.chat_id == "-1001234567890"
    assert args.slug == "placement-cell"
    assert args.type == "college"
    assert args.no_membership_check is True


def test_command_required():
    with pytest.raises(SystemExit):
        build_parser().parse_args([])
