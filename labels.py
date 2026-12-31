"""Turn the city's wording into short, consistent labels."""

# The city uses a fixed list of reasons. Each gets a short name and a group
# that answers "who could have prevented this?"
CAUSES = {
    "CHANGES IN SCOPE/DESIGN": ("Scope or design changed", "City decisions"),
    "BUDGETARY CONSTRAINTS": ("Budget constraints", "City decisions"),
    "NECESSARY PERMITS": ("Waiting on permits", "Waiting on others"),
    "LEGAL ISSUES": ("Legal issues", "Waiting on others"),
    "UTILITY WORK": ("Utility work scheduling", "Waiting on others"),
    "NON-CITY GRANT": ("Waiting on a non-city grant", "Waiting on others"),
    "STATE REQ CONTRACT": ("Waiting on state approval", "Waiting on others"),
    "SITE/FIELD CONDITION": ("Unexpected site conditions", "Surprises on site"),
    "HAZARDOUS CONDITION": ("Hazardous conditions found", "Surprises on site"),
    "UNAVAILABILITY OF PRODUCT": ("Materials unavailable", "Suppliers and contractors"),
    "CONTRACTOR DEFAULT": ("Contractor default", "Suppliers and contractors"),
    "NEW TECHNOLOGY": ("Waiting on new technology", "Suppliers and contractors"),
}
NO_REASON = ("No reason given", "No reason given")


def cause(text):
    """'PROJECT DELAYED DUE TO BUDGETARY CONSTRAINTS' -> (short name, group)."""
    if not isinstance(text, str) or not text.strip():
        return NO_REASON
    for key, label in CAUSES.items():
        if key in text.upper():
            return label
    return ("Other", "Other")


# The city has about 100 budget categories. The first match below wins,
# so specific words come before general ones.
TYPES = [
    ("Bridges", ["BRIDGE"]),
    ("Streets and sidewalks", ["PARKING"]),
    ("Water and sewers", ["SEWER", "WATER QUALITY", "WATER MAIN", "TRUNK", "WATER SUPPLY", "PLANT UPGRAD",
                          "PLANT COMPONENT", "BLUEBELT", "GREEN INFRASTRUCTURE PROGRAM", "CHRONICALLY FAILING",
                          "WATER POLLUTION", "TUNNEL", "DAM ", "CONVEYANCE", "PUMPING", "EXTENSIONS TO ACCOMMODATE",
                          "UTILITY RELOCATION", "AUGMENTATION"]),
    ("Parks and recreation", ["PARK", "PLAYGROUND", "BALLFIELD", "BEACH", "RECREATION", "ZOO", "TREE PLANTING"]),
    ("Streets and sidewalks", ["STREET", "SIDEWALK", "HIGHWAY", "PEDESTRIAN", "LAMPPOST", "SIGNAL", "TRAFFIC",
                               "RESURFAC"]),
    ("Waterfront and ferries", ["WATERFRONT", "FERRY", "PIER"]),
    ("Police, fire and courts", ["POLICE", "FIRE", "COURT", "CORRECTION OF FAC", "JAIL", "DETENTION"]),
    ("Shelters and social services", ["SHELTER", "HOMELESS", "SOCIAL SERVICE", "CHILD WELFARE", "CHILD CARE",
                                      "SENIOR", "HOUSING"]),
    ("Sanitation", ["GARAGE", "SANITATION", "WASTE", "MARINE TRANSFER"]),
    ("Health", ["CLINIC", "HEALTH", "HOSPITAL", "LABORATOR"]),
    ("Economic development", ["INDUSTRIAL", "COMMERCIAL", "MARKET", "NEIGHBORHOOD REVITAL", "DEVELOPMENT"]),
]
# If the category is too vague, fall back to what the agency mostly builds.
AGENCY_TYPES = {
    "NYPD": "Police, fire and courts", "FDNY": "Police, fire and courts", "DOC": "Police, fire and courts",
    "DPR": "Parks and recreation", "DEP": "Water and sewers", "DSNY": "Sanitation",
    "DHS": "Shelters and social services", "DOHMH": "Health", "DOT": "Streets and sidewalks",
    "EDC": "Economic development",
}


def project_type(category, agency=None):
    text = category.upper() if isinstance(category, str) else ""
    for name, words in TYPES:
        if any(word in text for word in words):
            return name
    return AGENCY_TYPES.get(agency, "Public buildings and other")
