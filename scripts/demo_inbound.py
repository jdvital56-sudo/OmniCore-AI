#!/usr/bin/env python3
"""
Demo for Module 2 — inbound lead bot (WhatsApp/Telegram simulator).

Replays the exact scenario from the MVP brief:
    User:  "Здравствуйте! Сдаётся ли 2-комнатная квартира в Dubai Marina до 8,000 AED?"

Run:
    python scripts/demo_inbound.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.inbound.dialog_manager import dialog_manager


def main() -> None:
    print("=" * 68)
    print("  OMNICORE-AI LEAD BOT DEMO (WhatsApp / Telegram simulator)")
    print("=" * 68)

    # The brief's opening question, then the real answers the bot asks for.
    opening = "Здравствуйте! Сдаётся ли 2-комнатная квартира в Dubai Marina до 8,000 AED?"
    answers = ["2", "Dubai Marina", "Сентябрь, начало месяца"]

    session = "demo:wa:+971500000001"
    print(f"\n  [new session {session}]")
    reply = dialog_manager.start(session, "whatsapp", name="Алексей", lang="ru")
    print(f"\n  Bot:    {reply['text']}")

    print(f"\n  User:   {opening}")
    reply = dialog_manager.handle(session, "whatsapp", opening)
    print(f"  Bot:    {reply['text']}")

    for answer in answers:
        print(f"\n  User:   {answer}")
        reply = dialog_manager.handle(session, "whatsapp", answer)
        print(f"  Bot:    {reply['text']}")

    print("\n" + "-" * 68)
    if reply.get("done"):
        print(f"  LEAD QUALIFICATION: {reply['temperature'].upper()} (score {reply['score']})")
        print("  Agent action:", {"hot": "Call within 15 minutes",
                                  "warm": "Call within the same day",
                                  "cold": "Add to nurture sequence"}[reply["temperature"]])
        print("-" * 68)
        print("\n  Suggested listings:")
        for l in reply.get("listings", []):
            print(f"    - {l['summary']}")
        print(f"\n  Booking link: {reply.get('booking_link', '')}")
    else:
        print("  Dialog did not complete — check the flow.")

    # Hot-lead notification has already been written to the DB + logs.


if __name__ == "__main__":
    main()
