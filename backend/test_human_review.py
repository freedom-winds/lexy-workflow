"""Test human review node executor."""
import sys
sys.path.insert(0, r'f:\projects\lexy_workflow\backend')

import asyncio
from app.executor.human_review import (
    HumanReviewPending, HumanReviewState, ReviewAction,
    execute_human_review_node,
)
from app.executor.context import ExecutionContext
from app.executor.node_status import NodeStatus


def test_review_raises_pending():
    ctx = ExecutionContext(initial_input={"request": "test"})
    ctx.set_node_output("node_script", {"sections": [{"title": "Intro"}]})
    cfg = {"id": "review1", "prompt": "Review the script", "source_node": "node_script"}

    try:
        asyncio.run(execute_human_review_node(cfg, ctx, run_id="run_1"))
        assert False, "Should have raised"
    except HumanReviewPending as e:
        s = e.review_state
        assert s.node_id == "review1"
        assert s.data_to_review == {"sections": [{"title": "Intro"}]}
        assert s.status == "pending"
        print("[PASS] human review raises pending")


def test_review_approve():
    ctx = ExecutionContext(initial_input={"request": "test"})
    ctx.set_node_output("node_script", {"sections": [{"title": "Intro"}]})
    cfg = {"id": "review1", "source_node": "node_script"}

    try:
        asyncio.run(execute_human_review_node(cfg, ctx, run_id="run_1"))
    except HumanReviewPending as e:
        s = e.review_state
        s.user_action = ReviewAction.APPROVE
        r = asyncio.run(execute_human_review_node(cfg, ctx, run_id="run_1", pending_review=s))
        assert r.status == NodeStatus.SUCCESS
        assert r.output == {"sections": [{"title": "Intro"}]}
        assert ctx.get_node_output("review1") == {"sections": [{"title": "Intro"}]}
        print("[PASS] human review approve")


def test_review_reject():
    ctx = ExecutionContext()
    ctx.set_node_output("node_a", {"data": "original"})
    cfg = {"id": "review2", "source_node": "node_a"}

    try:
        asyncio.run(execute_human_review_node(cfg, ctx, run_id="run_2"))
    except HumanReviewPending as e:
        s = e.review_state
        s.user_action = ReviewAction.REJECT
        r = asyncio.run(execute_human_review_node(cfg, ctx, run_id="run_2", pending_review=s))
        assert r.status == NodeStatus.CANCELLED
        assert r.error == "Rejected by user"
        print("[PASS] human review reject")


def test_review_edit_output():
    ctx = ExecutionContext()
    ctx.set_node_output("node_b", {"text": "old"})
    cfg = {"id": "review3", "source_node": "node_b"}

    try:
        asyncio.run(execute_human_review_node(cfg, ctx))
    except HumanReviewPending as e:
        s = e.review_state
        s.user_action = ReviewAction.EDIT_OUTPUT
        s.user_edits = {"text": "new edited"}
        r = asyncio.run(execute_human_review_node(cfg, ctx, pending_review=s))
        assert r.status == NodeStatus.SUCCESS
        assert r.output == {"text": "new edited"}
        assert ctx.get_node_output("review3") == {"text": "new edited"}
        print("[PASS] human review edit output")


def test_review_edit_input():
    ctx = ExecutionContext()
    ctx.set_node_output("node_c", {"draft": "v1"})
    cfg = {"id": "review4", "source_node": "node_c"}

    try:
        asyncio.run(execute_human_review_node(cfg, ctx))
    except HumanReviewPending as e:
        s = e.review_state
        s.user_action = ReviewAction.EDIT_INPUT
        s.user_edits = {"draft": "v2 edited"}
        r = asyncio.run(execute_human_review_node(cfg, ctx, pending_review=s))
        assert r.status == NodeStatus.SUCCESS
        assert r.output == {"draft": "v2 edited"}
        print("[PASS] human review edit input")


if __name__ == "__main__":
    test_review_raises_pending()
    test_review_approve()
    test_review_reject()
    test_review_edit_output()
    test_review_edit_input()
    print("\n=== ALL HUMAN REVIEW TESTS PASSED ===")
