"""Dynamic inspection templates per equipment category.

Templates are code-defined defaults created on demand for a category. New
categories can be added by adding a default here or by updating the template
row through the administrator API, without changing the inspection engine.

Expected values are instructions, not invented pass thresholds. Pass/fail is
decided by a qualified technician against manufacturer specifications and
approved procedures. Oxygen concentration and flow are measured with
calibrated instruments only and are never inferred from photos or AI.
"""

import json

from ...extensions import db
from ...models import EquipmentInspectionTemplate
from ...models.reliability import DEFAULT_WEIGHTS
from ...utils.security import new_id


def _t(code, name, description, test_type, expected, mandatory=True, critical=False, unit="", instrument=False, measurement=False):
    return {
        "code": code,
        "name": name,
        "description": description,
        "testType": test_type,
        "expected": expected,
        "unit": unit,
        "requiresInstrument": instrument,
        "requiresMeasurement": measurement,
        "mandatory": mandatory,
        "critical": critical,
    }


FLOW_EXPECTED = "Per manufacturer specification and approved procedure (calibrated flow meter)"
O2_EXPECTED = "Per manufacturer specification and approved procedure (calibrated oxygen analyzer)"
ELECTRICAL_EXPECTED = "Per manufacturer specification and relevant electrical safety standard (approved procedure)"

TEMPLATES = {
    "wheelchairs": {
        "name": "Wheelchair inspection",
        "validity_days": 180,
        "accessories": ["Seatbelt", "Footrests / footplates", "Armrests", "Brake locks", "Tyres / wheels"],
        "tests": [
            _t("frame_integrity", "Frame integrity", "Check the frame for cracks, bends, rust and weak welds.",
               "PHYSICAL", "No cracks, bends or structural damage", critical=True),
            _t("structural_deformation", "Structural deformation", "Check the frame and cross-brace for deformation.",
               "PHYSICAL", "No visible deformation"),
            _t("wheel_tyre_condition", "Wheel and tyre condition", "Check tyres, spokes, castors and axles.",
               "PHYSICAL", "Free rolling, no damage; tyres serviceable"),
            _t("footrest_armrest_stability", "Footrest and armrest stability", "Check locks and mounting points.",
               "PHYSICAL", "Footrests and armrests lock securely"),
            _t("rolling_and_folding_operation", "Rolling and folding operation", "Operate folding mechanism and roll the chair.",
               "OPERATIONAL", "Folds and rolls correctly as per manufacturer instructions"),
            _t("brake_locking_performance", "Brake locking performance", "Engage both wheel locks on a slope per procedure.",
               "SAFETY", "Wheels lock and hold; no slip", critical=True),
            _t("stability_mobility_check", "Stability and mobility check", "Check the chair on level ground and a small ramp per procedure.",
               "SAFETY", "Stable, no tipping or wheel lift", critical=True),
            _t("seatbelt_condition", "Seatbelt condition", "Check the seatbelt, buckle and anchor points.",
               "SAFETY", "Belt intact and buckle locks", mandatory=False),
            _t("load_rating_documentation", "Load rating documentation", "Check the manufacturer load rating label or manual.",
               "SAFETY", "Load rating documented by manufacturer", mandatory=True),
            _t("accessories_complete", "Accessories completeness", "Confirm the expected accessories are present and serviceable.",
               "ACCESSORIES", "All listed accessories present", mandatory=False),
        ],
    },
    "nebulizers": {
        "name": "Nebulizer inspection",
        "validity_days": 180,
        "accessories": ["Nebulizer chamber / cup", "Mask or mouthpiece", "Tubing", "Air filter", "Power cord"],
        "tests": [
            _t("power_electrical_condition", "Power supply and electrical condition", "Inspect plug, cable and housing.",
               "PHYSICAL", "No damage; insulation intact"),
            _t("tubing_connector_condition", "Tubing and connector condition", "Inspect tubing, cup and connectors.",
               "PHYSICAL", "No cracks, leaks or loose connectors"),
            _t("filter_condition", "Filter condition", "Check the intake filter.",
               "PHYSICAL", "Filter present and clean per manufacturer guidance"),
            _t("abnormal_noise_vibration", "Abnormal noise or vibration", "Run the compressor and listen/feel for abnormal noise.",
               "PHYSICAL", "Normal running sound per manufacturer specification"),
            _t("cleaning_disinfection_docs", "Cleaning and disinfection documentation", "Check the documented cleaning record.",
               "PHYSICAL", "Cleaning and disinfection record available"),
            _t("airflow_output_performance", "Airflow / output performance", "Measure flow or pressure output with a calibrated instrument.",
               "OPERATIONAL", FLOW_EXPECTED, critical=True, unit="L/min", instrument=True, measurement=True),
            _t("compressor_functionality", "Compressor functionality", "Run the compressor and verify consistent output.",
               "OPERATIONAL", "Runs continuously as per manufacturer instructions", critical=True),
            _t("electrical_safety_check", "Electrical safety test", "Electrical safety check using an approved tester per procedure.",
               "SAFETY", ELECTRICAL_EXPECTED, critical=True, instrument=True),
            _t("accessories_complete", "Accessories completeness", "Confirm the expected accessories are present and serviceable.",
               "ACCESSORIES", "All listed accessories present", mandatory=False),
        ],
    },
    "oxygen-equipment": {
        "name": "Oxygen concentrator inspection",
        "validity_days": 180,
        "accessories": ["Nasal cannula", "Oxygen tubing", "Humidifier bottle (if applicable)", "Air filter", "Power cord"],
        "tests": [
            _t("filter_condition", "Filter condition", "Check intake and cabinet filters.",
               "PHYSICAL", "Filters present, clean and within replacement schedule"),
            _t("tubing_connector_integrity", "Tubing and connector integrity", "Inspect outlet, tubing and connectors.",
               "PHYSICAL", "No leaks, cracks or loose connections"),
            _t("maintenance_history_check", "Maintenance history", "Review service records, filter changes and repairs.",
               "PHYSICAL", "Documented maintenance available", mandatory=False),
            _t("oxygen_concentration_measurement", "Oxygen concentration measurement",
               "Measure outlet oxygen concentration with a calibrated oxygen analyzer. Enter the measured value.",
               "OPERATIONAL", O2_EXPECTED, critical=True, unit="%", instrument=True, measurement=True),
            _t("flow_rate_verification", "Flow-rate verification",
               "Verify delivered flow at the marked settings with a calibrated flow meter. Enter the measured value.",
               "OPERATIONAL", FLOW_EXPECTED, critical=True, unit="L/min", instrument=True, measurement=True),
            _t("alarm_functionality", "Alarm functionality", "Test low oxygen, flow and power alarms per manufacturer manual.",
               "OPERATIONAL", "All alarms operate as per manufacturer specification", critical=True),
            _t("electrical_safety_check", "Electrical safety test", "Electrical safety check using an approved tester per procedure.",
               "SAFETY", ELECTRICAL_EXPECTED, critical=True, instrument=True),
            _t("accessories_complete", "Accessories completeness", "Confirm the expected accessories are present and serviceable.",
               "ACCESSORIES", "All listed accessories present", mandatory=False),
        ],
    },
    "hospital-beds": {
        "name": "Hospital bed inspection",
        "validity_days": 180,
        "accessories": ["Side rails", "Mattress (if included)", "Crank handles or remote", "Locking wheels / castors"],
        "tests": [
            _t("castor_wheel_condition", "Wheel and castor condition", "Inspect wheels, castors and brakes.",
               "PHYSICAL", "Wheels roll and lock correctly; no damage"),
            _t("motor_functionality", "Motor functionality (electric beds)", "Operate motors through full range where applicable.",
               "OPERATIONAL", "Motors operate smoothly as per manufacturer instructions", critical=True),
            _t("height_adjustment", "Height adjustment", "Adjust bed height through its full range.",
               "OPERATIONAL", "Height adjusts and holds as per manufacturer specification"),
            _t("backrest_leg_adjustment", "Backrest and leg adjustment", "Operate backrest and leg sections.",
               "OPERATIONAL", "Sections adjust and lock as per manufacturer specification"),
            _t("emergency_manual_lowering", "Emergency / manual lowering", "Test manual lowering mechanism where applicable.",
               "OPERATIONAL", "Manual lowering works as per manufacturer instructions", critical=True),
            _t("structural_stability", "Structural stability", "Check frame, joints and welds; push test per procedure.",
               "SAFETY", "No cracks, bends or instability", critical=True),
            _t("side_rail_locking", "Side-rail locking", "Check every side rail locks securely.",
               "SAFETY", "All side rails lock securely", critical=True),
            _t("wheel_locking", "Wheel locking", "Engage all wheel locks.",
               "SAFETY", "All wheels lock and hold", critical=True),
            _t("electrical_inspection", "Electrical inspection (where relevant)",
               "Inspect cables, controls and earthing on electric beds only.",
               "SAFETY", ELECTRICAL_EXPECTED, mandatory=False),
            _t("accessories_complete", "Accessories completeness", "Confirm the expected accessories are present and serviceable.",
               "ACCESSORIES", "All listed accessories present", mandatory=False),
        ],
    },
    "_generic": {
        "name": "General medical equipment inspection",
        "validity_days": 180,
        "accessories": ["Standard accessories listed by the manufacturer"],
        "tests": [
            _t("physical_condition", "Physical condition", "Inspect for damage, rust, cracks and missing parts.",
               "PHYSICAL", "No visible damage; complete as per manufacturer specification"),
            _t("operational_function", "Operational function", "Run the equipment and check basic function against the manufacturer manual.",
               "OPERATIONAL", "Operates as per manufacturer instructions"),
            _t("basic_safety_check", "Basic safety check", "Check guards, locks, cables and stability per approved procedure.",
               "SAFETY", "Passes approved safety procedure", critical=True),
            _t("accessories_complete", "Accessories completeness", "Confirm standard accessories are present and serviceable.",
               "ACCESSORIES", "Standard accessories present", mandatory=False),
        ],
    },
}


def template_defaults_for(category):
    """Pick the template definition for a category (fallback: generic)."""
    slug = (getattr(category, "slug", "") or "").strip().lower()
    if slug in TEMPLATES:
        return TEMPLATES[slug]
    return TEMPLATES["_generic"]


def ensure_template(category):
    """Return the category template, creating it from defaults when missing."""
    template = db.session.execute(
        db.select(EquipmentInspectionTemplate).where(EquipmentInspectionTemplate.category_id == category.id)
    ).scalar_one_or_none()
    if template:
        return template
    defaults = template_defaults_for(category)
    template = EquipmentInspectionTemplate(
        id=new_id("tpl"),
        category_id=category.id,
        name=defaults["name"],
        version=1,
        tests_json=json.dumps(defaults["tests"]),
        weights_json=json.dumps(DEFAULT_WEIGHTS),
        expected_accessories_json=json.dumps(defaults["accessories"]),
        validity_days=defaults["validity_days"],
        inspection_mandatory=True,
    )
    db.session.add(template)
    db.session.flush()
    return template
