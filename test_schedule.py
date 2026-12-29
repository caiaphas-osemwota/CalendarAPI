"""Run the scheduler on two local feeds without touching a real calendar."""

import os
import runpy
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from icalendar import Calendar


def feed(*events):
    parts = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CalendarAPI//Test//EN"]
    for i, event in enumerate(events):
        parts.extend(["BEGIN:VEVENT", f"UID:{i}@example.org", *event, "END:VEVENT"])
    return Mock(content="\r\n".join(parts + ["END:VCALENDAR", ""]).encode("utf-8"))


class ScheduleTest(unittest.TestCase):
    def schedule(self, homework):
        # Indianapolis in July is four hours behind UTC. The first lecture
        # starts at 9 AM local time and the second uses a floating time.
        lectures = feed(
            ["SUMMARY:Lab", "DTSTART:20260708T130000Z", "DTEND:20260708T140000Z"],
            ["SUMMARY:Seminar", "DTSTART:20260708T140000", "DTEND:20260708T150000"],
        )
        script = Path(__file__).resolve().with_name("main.py")
        with tempfile.TemporaryDirectory() as folder:
            previous = Path.cwd()
            try:
                os.chdir(folder)
                downloads = patch("requests.get", side_effect=[lectures, homework])
                hours = patch("builtins.input", side_effect=["08:00 AM", "06:00 PM"])
                with patch("dotenv.load_dotenv"), downloads, hours:
                    runpy.run_path(str(script))
                data = Path("my.ics").read_bytes()
            finally:
                os.chdir(previous)
        self.assertNotIn(b"\r\r\n", data)
        return Calendar.from_ical(data).walk("VEVENT")

    def test_local_study_hour_round_trips(self):
        homework = feed(["SUMMARY:Énergie due", "DESCRIPTION:PHYS 251", "DTSTART:20260708T170000"])
        (event,) = self.schedule(homework)
        self.assertEqual(str(event["SUMMARY"]), "Énergie due Study")
        self.assertEqual(event.decoded("DTSTART"), datetime(2026, 7, 8, 12, tzinfo=timezone.utc))
        self.assertEqual(event.decoded("DTEND"), datetime(2026, 7, 8, 13, tzinfo=timezone.utc))

    def test_no_assignments_writes_an_empty_calendar(self):
        self.assertEqual(self.schedule(feed()), [])
