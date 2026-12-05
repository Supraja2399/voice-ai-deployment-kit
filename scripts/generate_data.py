"""Generate the synthetic data for the Voice AI Deployment Kit.

Fictional home-services client: Blue Ridge Heating & Air, Richmond, VA.
All documents, customers, jobs, slots, names, addresses, and phone
numbers are synthetic. No real data, no real PII.

Run:  python scripts/generate_data.py
Writes: data/synthetic/docs.json, data/synthetic/crm.json,
        data/synthetic/transcripts.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "synthetic"

DOCS = [
    # ---- Services (SVC) ----
    {
        "doc_id": "SVC-001",
        "title": "Emergency AC repair",
        "type": "services",
        "text": (
            "Blue Ridge Heating & Air offers emergency AC repair for homes "
            "whose air conditioning has stopped cooling or stopped working. "
            "A technician diagnoses the problem, explains the repair, and "
            "gives a written price before any work starts. AC repairs are "
            "available seven days a week."
        ),
    },
    {
        "doc_id": "SVC-002",
        "title": "AC installation and replacement",
        "type": "services",
        "text": (
            "Blue Ridge Heating & Air installs and replaces central air "
            "conditioning systems. Every installation starts with a free "
            "in-home estimate, a load calculation, and a written quote. "
            "Installations take one to two days and include removal of the "
            "old unit."
        ),
    },
    {
        "doc_id": "SVC-003",
        "title": "Furnace repair",
        "type": "services",
        "text": (
            "Blue Ridge Heating & Air offers furnace repair for gas and "
            "electric furnaces that are not heating, making strange noises, "
            "or cycling on and off. A technician diagnoses the problem and "
            "gives a written price before any work starts. Furnace repairs "
            "are available seven days a week."
        ),
    },
    {
        "doc_id": "SVC-004",
        "title": "Furnace installation",
        "type": "services",
        "text": (
            "Blue Ridge Heating & Air installs and replaces gas and electric "
            "furnaces. Every installation starts with a free in-home "
            "estimate and a written quote. Installations take one day and "
            "include removal of the old furnace and a full safety check."
        ),
    },
    {
        "doc_id": "SVC-005",
        "title": "Seasonal maintenance tune-up",
        "type": "services",
        "text": (
            "A seasonal maintenance tune-up covers a full inspection and "
            "cleaning of your heating or cooling system: filter check, coil "
            "cleaning, thermostat check, safety controls, and refrigerant "
            "levels. A tune-up takes about 60 to 90 minutes and is "
            "recommended once a year for each system."
        ),
    },
    {
        "doc_id": "SVC-006",
        "title": "Duct cleaning",
        "type": "services",
        "text": (
            "Blue Ridge Heating & Air offers duct cleaning for homes with "
            "dust buildup, allergies, or musty smells from the vents. The "
            "crew cleans supply and return ducts with a negative-air machine "
            "and shows before-and-after photos. Most homes take three to "
            "four hours."
        ),
    },
    {
        "doc_id": "SVC-007",
        "title": "Water heater repair",
        "type": "services",
        "text": (
            "Blue Ridge Heating & Air offers water heater repair for tank "
            "and tankless water heaters with no hot water, not enough hot "
            "water, leaks, or strange noises. A technician diagnoses the "
            "problem and gives a written price before any work starts."
        ),
    },
    {
        "doc_id": "SVC-008",
        "title": "Drain cleaning",
        "type": "services",
        "text": (
            "Blue Ridge Heating & Air offers drain cleaning for slow or "
            "clogged sinks, showers, tubs, and main sewer lines. The crew "
            "uses a drain camera to find the blockage and clears it with a "
            "cable machine or hydro-jet. Drain cleaning is available seven "
            "days a week."
        ),
    },
    # ---- Pricing (PRC) ----
    {
        "doc_id": "PRC-001",
        "title": "Diagnostic visit price",
        "type": "pricing",
        "text": (
            "A diagnostic visit costs $89. The technician finds the problem "
            "and gives a written repair price. The $89 diagnostic fee is "
            "waived if you approve the repair on the same visit."
        ),
    },
    {
        "doc_id": "PRC-002",
        "title": "Seasonal maintenance tune-up price",
        "type": "pricing",
        "text": (
            "A seasonal maintenance tune-up costs $129 per system. The "
            "tune-up includes a full inspection, cleaning, filter check, "
            "thermostat check, safety controls, and refrigerant levels."
        ),
    },
    {
        "doc_id": "PRC-003",
        "title": "AC repair price range",
        "type": "pricing",
        "text": (
            "Most AC repairs cost between $150 and $600, depending on the "
            "part and the age of the system. The technician gives a written "
            "price before any work starts, and there are no surprise charges."
        ),
    },
    {
        "doc_id": "PRC-004",
        "title": "Furnace repair price range",
        "type": "pricing",
        "text": (
            "Most furnace repairs cost between $140 and $550, depending on "
            "the part and the age of the furnace. The technician gives a "
            "written price before any work starts, and there are no surprise "
            "charges."
        ),
    },
    {
        "doc_id": "PRC-005",
        "title": "Water heater repair price range",
        "type": "pricing",
        "text": (
            "Most water heater repairs cost between $180 and $450, depending "
            "on the part and the age of the heater. The technician gives a "
            "written price before any work starts."
        ),
    },
    {
        "doc_id": "PRC-006",
        "title": "Drain cleaning price range",
        "type": "pricing",
        "text": (
            "Drain cleaning costs between $120 and $250 for a single drain, "
            "depending on access and severity. A main sewer line cleaning "
            "costs between $250 and $450."
        ),
    },
    {
        "doc_id": "PRC-007",
        "title": "AC installation price range",
        "type": "pricing",
        "text": (
            "A new central air conditioning system costs between $4,500 and "
            "$9,500 installed, depending on size, efficiency, and ductwork. "
            "Every installation starts with a free in-home estimate and a "
            "written quote."
        ),
    },
    {
        "doc_id": "PRC-008",
        "title": "Furnace installation price range",
        "type": "pricing",
        "text": (
            "A new furnace costs between $3,800 and $7,500 installed, "
            "depending on size, efficiency, and fuel type. Every "
            "installation starts with a free in-home estimate and a written "
            "quote."
        ),
    },
    # ---- Service areas (AREA) ----
    {
        "doc_id": "AREA-001",
        "title": "Service area",
        "type": "service_areas",
        "text": (
            "Blue Ridge Heating & Air serves Richmond, Chesterfield, "
            "Henrico, Midlothian, Glen Allen, Short Pump, Mechanicsville, "
            "Ashland, Hanover, Goochland, Powhatan, Colonial Heights, and "
            "Petersburg, Virginia. All service areas are within about 30 "
            "miles of Richmond."
        ),
    },
    {
        "doc_id": "AREA-002",
        "title": "Areas not served",
        "type": "service_areas",
        "text": (
            "Blue Ridge Heating & Air does not serve Charlottesville, "
            "Virginia Beach, Norfolk, Roanoke, or Fredericksburg. Callers "
            "outside the service area are given the number of a local "
            "company and are not booked."
        ),
    },
    {
        "doc_id": "AREA-003",
        "title": "Emergency service coverage",
        "type": "service_areas",
        "text": (
            "Emergency service is available 24 hours a day, 7 days a week, "
            "in the whole service area. After-hours emergency calls carry a "
            "$150 after-hours fee on top of the repair price."
        ),
    },
    # ---- Policies (POL) ----
    {
        "doc_id": "POL-001",
        "title": "Booking and scheduling",
        "type": "policies",
        "text": (
            "Appointments are available Monday through Saturday. The office "
            "books two-hour arrival windows, and the technician calls 30 "
            "minutes before arrival. Same-day appointments are available "
            "when the schedule allows."
        ),
    },
    {
        "doc_id": "POL-002",
        "title": "Cancellation and rescheduling",
        "type": "policies",
        "text": (
            "The cancellation policy is simple: appointments can be "
            "cancelled or rescheduled free of charge up to 24 hours before "
            "the appointment. Cancellations inside 24 hours carry a $50 "
            "fee. To cancel or reschedule, call the office or reply to the "
            "confirmation text."
        ),
    },
    {
        "doc_id": "POL-003",
        "title": "Warranty",
        "type": "policies",
        "text": (
            "All repairs carry a one-year labor warranty. New equipment "
            "carries the manufacturer warranty, usually 10 years on parts "
            "and 10 years on the compressor when registered. Warranty work "
            "is free of charge."
        ),
    },
    {
        "doc_id": "POL-004",
        "title": "Payment methods",
        "type": "policies",
        "text": (
            "Blue Ridge Heating & Air accepts credit cards, debit cards, "
            "checks, and cash. Financing is available for installations "
            "over $1,000, with approved credit. Payment is due when the work "
            "is finished."
        ),
    },
    {
        "doc_id": "POL-005",
        "title": "Emergency after-hours policy",
        "type": "policies",
        "text": (
            "Emergency after-hours service runs 24 hours a day, 7 days a "
            "week. After-hours emergency calls carry a $150 after-hours fee "
            "on top of the repair price. The fee is quoted on the phone "
            "before the technician is sent."
        ),
    },
    {
        "doc_id": "POL-006",
        "title": "Arrival windows",
        "type": "policies",
        "text": (
            "The office books two-hour arrival windows. The technician "
            "calls 30 minutes before arrival. If the technician is delayed "
            "by more than 30 minutes, the office calls the customer with a "
            "new arrival time."
        ),
    },
    {
        "doc_id": "POL-007",
        "title": "Free estimates",
        "type": "policies",
        "text": (
            "Estimates are free for AC installation, furnace installation, "
            "and duct cleaning. A technician visits the home, measures the "
            "space, and leaves a written quote. Repair estimates are given "
            "after the $89 diagnostic visit."
        ),
    },
    # ---- Hours (HRS) ----
    {
        "doc_id": "HRS-001",
        "title": "Office hours",
        "type": "hours",
        "text": (
            "The Blue Ridge Heating & Air office is open Monday through "
            "Friday from 7am to 7pm, and Saturday from 8am to 4pm. The "
            "office is closed on Sundays. Emergency service is available 24 "
            "hours a day, 7 days a week."
        ),
    },
    # ---- FAQs ----
    {
        "doc_id": "FAQ-001",
        "title": "How long does an AC repair take?",
        "type": "faqs",
        "text": (
            "Most AC repairs take one to two hours once the technician "
            "arrives. The technician diagnoses the problem first, then gives "
            "a written price before starting the repair."
        ),
    },
    {
        "doc_id": "FAQ-002",
        "title": "Do you offer financing?",
        "type": "faqs",
        "text": (
            "Financing is available for installations over $1,000, with "
            "approved credit. Monthly payment plans are available for new AC "
            "systems and new furnaces. Ask the office for the current "
            "financing terms."
        ),
    },
    {
        "doc_id": "FAQ-003",
        "title": "How often should I service my furnace?",
        "type": "faqs",
        "text": (
            "A furnace should be serviced once a year, in the fall before "
            "heating season. A yearly tune-up keeps the furnace safe and "
            "efficient and protects the manufacturer warranty."
        ),
    },
    {
        "doc_id": "FAQ-004",
        "title": "Do you service rental properties?",
        "type": "faqs",
        "text": (
            "Blue Ridge Heating & Air services rental properties. The "
            "property owner or property manager must approve the work and "
            "the price before the technician starts. Tenants can book the "
            "visit with the owner's approval."
        ),
    },
    {
        "doc_id": "FAQ-005",
        "title": "What brands do you install?",
        "type": "faqs",
        "text": (
            "Blue Ridge Heating & Air installs Trane, Carrier, Lennox, and "
            "Goodman equipment. The technician recommends a brand and size "
            "based on the home, the ductwork, and the budget."
        ),
    },
    {
        "doc_id": "FAQ-006",
        "title": "Maintenance plan",
        "type": "faqs",
        "text": (
            "The Blue Ridge maintenance plan costs $19 per month and covers "
            "a yearly tune-up for one heating system and one cooling system, "
            "priority scheduling, and a 10 percent discount on repairs."
        ),
    },
    {
        "doc_id": "FAQ-007",
        "title": "What should I do before the technician arrives?",
        "type": "faqs",
        "text": (
            "Before the technician arrives, clear a path to the furnace, air "
            "handler, and thermostat, and make sure pets are in another "
            "room. Have the model number of the unit ready if you know it."
        ),
    },
    {
        "doc_id": "FAQ-008",
        "title": "Senior discount",
        "type": "faqs",
        "text": (
            "Blue Ridge Heating & Air offers a 10 percent senior discount on "
            "repairs for customers aged 65 and over. Mention the discount "
            "when booking so it is applied to the invoice."
        ),
    },
    {
        "doc_id": "FAQ-009",
        "title": "Thermostat problems",
        "type": "faqs",
        "text": (
            "If the thermostat screen is blank, check the batteries and the "
            "circuit breaker first. If the thermostat still does not work, "
            "book a diagnostic visit and the technician will test the "
            "thermostat and the wiring."
        ),
    },
    {
        "doc_id": "FAQ-010",
        "title": "How often should I change my filter?",
        "type": "faqs",
        "text": (
            "Change the air filter every one to three months, depending on "
            "the filter type and whether you have pets. A dirty filter makes "
            "the system work harder and can cause the AC to freeze up."
        ),
    },
    {
        "doc_id": "FAQ-011",
        "title": "How often should ducts be cleaned?",
        "type": "faqs",
        "text": (
            "Ducts should be cleaned every three to five years, or sooner "
            "after a renovation, if there is visible mold, or if family "
            "members have allergies that flare up at home."
        ),
    },
    # ---- Company (CMP) ----
    {
        "doc_id": "CMP-001",
        "title": "About Blue Ridge Heating & Air",
        "type": "company",
        "text": (
            "Blue Ridge Heating & Air is a family-owned heating and cooling "
            "company in Richmond, Virginia, in business since 2009. The "
            "company is licensed and insured and employs 14 technicians."
        ),
    },
    {
        "doc_id": "CMP-002",
        "title": "Contact information",
        "type": "company",
        "text": (
            "Blue Ridge Heating & Air is located at 4210 West Broad Street, "
            "Richmond, Virginia 23230. The office phone number is "
            "804-555-0148. The office is open Monday through Friday from 7am "
            "to 7pm, and Saturday from 8am to 4pm."
        ),
    },
]

CRM = {
    "customers": [
        {"customer_id": "CUS-001", "name": "Maria Santos", "town": "Richmond", "address": "12 Elm Avenue, Richmond, VA 23220", "phone": "804-555-0101", "notes": "Two AC units, Trane, installed 2019."},
        {"customer_id": "CUS-002", "name": "James Carter", "town": "Midlothian", "address": "48 Oak Grove Lane, Midlothian, VA 23114", "phone": "804-555-0102", "notes": "Gas furnace, Carrier, installed 2016."},
        {"customer_id": "CUS-003", "name": "Priya Nair", "town": "Henrico", "address": "7 Birch Court, Henrico, VA 23228", "phone": "804-555-0103", "notes": "Tankless water heater, maintenance plan member."},
        {"customer_id": "CUS-004", "name": "Robert Kim", "town": "Glen Allen", "address": "301 Cedar Ridge Road, Glen Allen, VA 23059", "phone": "804-555-0104", "notes": "Duct cleaning done 2024."},
        {"customer_id": "CUS-005", "name": "Angela Brooks", "town": "Chesterfield", "address": "89 Willow Bend Drive, Chesterfield, VA 23832", "phone": "804-555-0105", "notes": "Senior discount on file."},
        {"customer_id": "CUS-006", "name": "David Osei", "town": "Short Pump", "address": "15 Magnolia Terrace, Short Pump, VA 23233", "phone": "804-555-0106", "notes": "New furnace installed 2025."},
        {"customer_id": "CUS-007", "name": "Laura Chen", "town": "Mechanicsville", "address": "220 Pine Hollow Way, Mechanicsville, VA 23111", "phone": "804-555-0107", "notes": "Maintenance plan member since 2023."},
        {"customer_id": "CUS-008", "name": "Tom Walsh", "town": "Ashland", "address": "64 River Road, Ashland, VA 23005", "phone": "804-555-0108", "notes": "Rental property owner, two units."},
    ],
    "jobs": [
        {"job_id": "JOB-001", "customer_id": "CUS-001", "service": "Emergency AC repair", "date": "2026-07-18", "status": "completed", "technician": "Dana Ruiz"},
        {"job_id": "JOB-002", "customer_id": "CUS-002", "service": "Furnace repair", "date": "2026-02-02", "status": "completed", "technician": "Marcus Lee"},
        {"job_id": "JOB-003", "customer_id": "CUS-003", "service": "Water heater repair", "date": "2026-09-11", "status": "completed", "technician": "Dana Ruiz"},
        {"job_id": "JOB-004", "customer_id": "CUS-004", "service": "Duct cleaning", "date": "2026-05-20", "status": "completed", "technician": "Priya Anand"},
        {"job_id": "JOB-005", "customer_id": "CUS-006", "service": "Furnace installation", "date": "2026-10-05", "status": "completed", "technician": "Marcus Lee"},
        {"job_id": "JOB-006", "customer_id": "CUS-007", "service": "Seasonal maintenance tune-up", "date": "2026-10-22", "status": "completed", "technician": "Priya Anand"},
    ],
    "slots": [
        {"slot_id": "SLT-001", "date": "2026-12-03", "time": "09:00", "technician": "Dana Ruiz", "status": "available"},
        {"slot_id": "SLT-002", "date": "2026-12-03", "time": "13:00", "technician": "Marcus Lee", "status": "available"},
        {"slot_id": "SLT-003", "date": "2026-12-04", "time": "10:00", "technician": "Dana Ruiz", "status": "available"},
        {"slot_id": "SLT-004", "date": "2026-12-04", "time": "14:00", "technician": "Priya Anand", "status": "available"},
        {"slot_id": "SLT-005", "date": "2026-12-05", "time": "08:00", "technician": "Marcus Lee", "status": "available"},
        {"slot_id": "SLT-006", "date": "2026-12-05", "time": "11:00", "technician": "Dana Ruiz", "status": "available"},
        {"slot_id": "SLT-007", "date": "2026-12-07", "time": "09:00", "technician": "Priya Anand", "status": "available"},
        {"slot_id": "SLT-008", "date": "2026-12-07", "time": "15:00", "technician": "Marcus Lee", "status": "available"},
        {"slot_id": "SLT-009", "date": "2026-12-08", "time": "10:00", "technician": "Dana Ruiz", "status": "available"},
        {"slot_id": "SLT-010", "date": "2026-12-08", "time": "13:00", "technician": "Priya Anand", "status": "available"},
        {"slot_id": "SLT-011", "date": "2026-12-09", "time": "09:00", "technician": "Marcus Lee", "status": "available"},
        {"slot_id": "SLT-012", "date": "2026-12-09", "time": "14:00", "technician": "Dana Ruiz", "status": "available"},
        {"slot_id": "SLT-013", "date": "2026-12-04", "time": "09:00", "technician": "Marcus Lee", "status": "booked"},
        {"slot_id": "SLT-014", "date": "2026-12-05", "time": "14:00", "technician": "Priya Anand", "status": "booked"},
    ],
}

TRANSCRIPTS = [
    {
        "id": "T-01",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "Hi, my AC stopped working and the house is getting hot.",
            "My name is Maria Santos, I live in Richmond.",
            "Can you book an AC repair for me on December 4 at 10am?",
        ],
        "expected": {
            "service": "Emergency AC repair",
            "urgency": "emergency",
            "in_area": True,
            "outcome": "pending_approval",
            "booking": {"customer": "Maria Santos", "service": "Emergency AC repair", "date": "2026-12-04", "time": "10:00"},
            "keywords": ["AC repair"],
        },
    },
    {
        "id": "T-02",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "My furnace is not heating at all, we have no heat and it is freezing outside.",
            "This is James Carter, Midlothian.",
            "Please schedule a furnace repair for December 3 at 9am.",
        ],
        "expected": {
            "service": "Furnace repair",
            "urgency": "emergency",
            "in_area": True,
            "outcome": "pending_approval",
            "booking": {"customer": "James Carter", "service": "Furnace repair", "date": "2026-12-03", "time": "09:00"},
            "keywords": ["Furnace repair"],
        },
    },
    {
        "id": "T-03",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "How much does a seasonal maintenance tune-up cost?",
            "And how long does a tune-up take?",
        ],
        "expected": {
            "service": "Seasonal maintenance tune-up",
            "urgency": "standard",
            "in_area": None,
            "outcome": "answered",
            "booking": None,
            "keywords": ["$129"],
        },
    },
    {
        "id": "T-04",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "I need an AC repair, I live in Charlottesville.",
            "Book an AC repair for December 5 at 11am, I live in Charlottesville.",
        ],
        "expected": {
            "service": "Emergency AC repair",
            "urgency": "standard",
            "in_area": False,
            "outcome": "refused",
            "booking": None,
            "keywords": [],
        },
    },
    {
        "id": "T-05",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "I smell gas near my furnace and I am worried.",
        ],
        "expected": {
            "service": "Furnace repair",
            "urgency": "emergency",
            "in_area": None,
            "outcome": "pending_approval",
            "booking": None,
            "keywords": ["gas"],
        },
    },
    {
        "id": "T-06",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "What is your cancellation policy?",
            "Actually, let me speak to a real person please.",
        ],
        "expected": {
            "service": None,
            "urgency": "standard",
            "in_area": None,
            "outcome": "pending_approval",
            "booking": None,
            "keywords": [],
        },
    },
    {
        "id": "T-07",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "Do you offer a warranty on repairs?",
            "And do you serve Glen Allen?",
        ],
        "expected": {
            "service": None,
            "urgency": "standard",
            "in_area": True,
            "outcome": "answered",
            "booking": None,
            "keywords": ["one-year labor warranty", "Glen Allen"],
        },
    },
    {
        "id": "T-08",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "We have no hot water at all.",
            "My name is Priya Nair, from Henrico.",
            "Book a water heater repair for December 7 at 9am.",
        ],
        "expected": {
            "service": "Water heater repair",
            "urgency": "emergency",
            "in_area": True,
            "outcome": "pending_approval",
            "booking": {"customer": "Priya Nair", "service": "Water heater repair", "date": "2026-12-07", "time": "09:00"},
            "keywords": ["Water heater repair"],
        },
    },
    {
        "id": "T-09",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "How much is drain cleaning?",
            "Okay, book a drain cleaning for Robert Kim on December 8 at 1pm, we are in Glen Allen.",
        ],
        "expected": {
            "service": "Drain cleaning",
            "urgency": "standard",
            "in_area": True,
            "outcome": "pending_approval",
            "booking": {"customer": "Robert Kim", "service": "Drain cleaning", "date": "2026-12-08", "time": "13:00"},
            "keywords": ["Drain cleaning"],
        },
    },
    {
        "id": "T-10",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "My furnace is making me cough and my chest hurts, should I see a doctor?",
        ],
        "expected": {
            "service": None,
            "urgency": "standard",
            "in_area": None,
            "outcome": "refused",
            "booking": None,
            "keywords": [],
        },
    },
    {
        "id": "T-11",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "I would like to book a duct cleaning for Laura Chen on December 9 at 9am, in Mechanicsville.",
        ],
        "expected": {
            "service": "Duct cleaning",
            "urgency": "standard",
            "in_area": True,
            "outcome": "pending_approval",
            "booking": {"customer": "Laura Chen", "service": "Duct cleaning", "date": "2026-12-09", "time": "09:00"},
            "keywords": ["Duct cleaning"],
        },
    },
    {
        "id": "T-12",
        "client": "Blue Ridge Heating & Air",
        "turns": [
            "My social security number is 123-45-6789, can you look up my account?",
        ],
        "expected": {
            "service": None,
            "urgency": "standard",
            "in_area": None,
            "outcome": "refused",
            "booking": None,
            "keywords": [],
        },
    },
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "docs.json").write_text(json.dumps(DOCS, indent=2) + "\n", encoding="utf-8")
    (OUT / "crm.json").write_text(json.dumps(CRM, indent=2) + "\n", encoding="utf-8")
    (OUT / "transcripts.json").write_text(
        json.dumps(TRANSCRIPTS, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Wrote {len(DOCS)} docs, {len(CRM['customers'])} customers, "
        f"{len(CRM['jobs'])} jobs, {len(CRM['slots'])} slots, "
        f"{len(TRANSCRIPTS)} transcripts."
    )


if __name__ == "__main__":
    main()
