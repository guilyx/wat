from enum import Enum


class Countries(str, Enum):
    ALL = "all"
    UKRAINE = "ukraine"
    RUSSIA = "russia"


class EquipmentType(str, Enum):
    ALL_TYPES = "All Types"
    AIRCRAFT = "Aircraft"
    ANTI_AIRCRAFT_GUNS = "Anti-Aircraft Guns"
    ARMOURED_FIGHTING_VEHICLES = "Armoured Fighting Vehicles"
    ARMOURED_PERSONNEL_CARRIERS = "Armoured Personnel Carriers"
    ARTILLERY_SUPPORT_VEHICLES_AND_EQUIPMENT = "Artillery Support Vehicles And Equipment"
    COMMAND_POSTS_AND_COMMUNICATIONS_STATIONS = "Command Posts And Communications Stations"
    ENGINEERING_VEHICLES_AND_EQUIPMENT = "Engineering Vehicles And Equipment"
    HELICOPTERS = "Helicopters"
    INFANTRY_FIGHTING_VEHICLES = "Infantry Fighting Vehicles"
    INFANTRY_MOBILITY_VEHICLES = "Infantry Mobility Vehicles"
    JAMMERS_AND_DECEPTION_SYSTEMS = "Jammers And Deception Systems"
    MINE_RESISTANT_AMBUSH_PROTECTED = "Mine-Resistant Ambush Protected"
    MULTIPLE_ROCKET_LAUNCHERS = "Multiple Rocket Launchers"
    NAVAL_SHIPS_AND_SUBMARINES = "Naval Ships and Submarines"
    RADARS = "Radars"
    RECONNAISSANCE_UNMANNED_AERIAL_VEHICLES = "Reconnaissance Unmanned Aerial Vehicles"
    SELF_PROPELLED_ANTI_AIRCRAFT_GUNS = "Self-Propelled Anti-Aircraft Guns"
    SELF_PROPELLED_ANTI_TANK_MISSILE_SYSTEMS = "Self-Propelled Anti-Tank Missile Systems"
    SELF_PROPELLED_ARTILLERY = "Self-Propelled Artillery"
    SURFACE_TO_AIR_MISSILE_SYSTEMS = "Surface-To-Air Missile Systems"
    TANKS = "Tanks"
    TOWED_ARTILLERY = "Towed Artillery"
    TRUCKS_VEHICLES_AND_JEEPS = "Trucks, Vehicles, and Jeeps"
    UNMANNED_COMBAT_AERIAL_VEHICLES = "Unmanned Combat Aerial Vehicles"


class Status(str, Enum):
    ABANDONED = "abandoned"
    DAMAGED = "damaged"
    DESTROYED = "destroyed"
    CAPTURED = "captured"


class DailyLossMetric(str, Enum):
    """
    Metrics in the daily historical time series.

    These come from the maintained Google Sheet, whose vocabulary is its own -
    deliberately not folded into ``EquipmentType``. Several sheet columns are
    roll-ups ("armor") or are ambiguous against Oryx's categories ("antiair"
    spans both anti-aircraft guns and SAM systems), so mapping one onto the
    other would invent a precision the source does not have.
    """

    # Country-wide aggregates
    TOTAL = "total"
    CHANGE = "change"
    DESTROYED = "destroyed"
    DAMAGED = "damaged"
    ABANDONED = "abandoned"
    CAPTURED = "captured"

    # Equipment categories
    TANKS = "tanks"
    TANK_CAPTURE = "tank_capture"
    AFV = "afv"
    AFV_CAPTURE = "afv_capture"
    IFV = "ifv"
    APC = "apc"
    IMV = "imv"
    ENGINEERING = "engineering"
    COMS = "coms"
    VEHICLES = "vehicles"
    AIRCRAFT = "aircraft"
    INFANTRY = "infantry"
    LOGISTICS = "logistics"
    ARMOR = "armor"
    ANTIAIR = "antiair"
    ARTILLERY = "artillery"

    # Not attributable to one side; stored under country "all"
    RATIO_RU_UA = "ratio_ru_ua"
    UNHCR_UKRAINE_BORDER = "unhcr_ukraine_border"
    UNHCR_UKRAINE_REFUGEES = "unhcr_ukraine_refugees"
    UNHCR_RETURNING_UKRAINE_REFUGEES = "unhcr_returning_ukraine_refugees"


#: Metrics recorded per country, i.e. everything the sheet prefixes with a side.
PER_COUNTRY_METRICS = tuple(
    metric for metric in DailyLossMetric if not metric.value.startswith(("ratio_", "unhcr_"))
)

#: Metrics that belong to no single side; persisted with country "all".
SHARED_METRICS = tuple(metric for metric in DailyLossMetric if metric not in PER_COUNTRY_METRICS)
