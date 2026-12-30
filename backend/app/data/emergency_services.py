"""Multi-country emergency services data (verified sources only)."""

EMERGENCY_SERVICES = {
    "LB": {
        "country_name_ar": "لبنان",
        "country_name_en": "Lebanon",
        "services": [
            {"type": "ambulance", "number": "140", "region": None, "source": "Lebanese Red Cross", "source_url": "https://www.redcross.org.lb",     "verified": False, "last_checked": "2026-11-28", "status": "unverified"},
            {"type": "civil_defense", "number": "125", "region": None, "source": "Lebanese Civil Defense", "source_url": "https://www.civildefense.gov.lb",     "verified": False, "last_checked": "2026-11-28", "status": "unverified"},
            {"type": "police", "number": "112", "region": None, "source": "Internal Security Forces", "source_url": "https://www.isf.gov.lb",     "verified": False, "last_checked": "2026-11-28", "status": "unverified"},
            {"type": "fire", "number": "175", "region": "Beirut", "source": "Beirut Fire Brigade", "source_url": "https://www.beirut.gov.lb",     "verified": False, "last_checked": "2026-11-28", "status": "unverified"},
        ],
    },
    "AE": {
        "country_name_ar": "الإمارات العربية المتحدة",
        "country_name_en": "United Arab Emirates",
        "services": [
            {"type": "police", "number": "999", "region": None, "source": "UAE Ministry of Interior", "source_url": "https://www.moi.gov.ae",     "verified": False, "last_checked": "2026-11-28", "status": "unverified"},
            {"type": "ambulance", "number": "998", "region": None, "source": "UAE National Ambulance", "source_url": "https://www.nationalambulance.ae",     "verified": False, "last_checked": "2026-11-28", "status": "unverified"},
            {"type": "fire", "number": "997", "region": None, "source": "UAE Civil Defence", "source_url": "https://www.civildefence.gov.ae",     "verified": False, "last_checked": "2026-11-28", "status": "unverified"},
        ],
    },
    "SA": {
        "country_name_ar": "المملكة العربية السعودية",
        "country_name_en": "Saudi Arabia",
        "services": [
            {"type": "police", "number": "999", "region": None, "source": "Saudi Ministry of Interior", "source_url": "https://www.moi.gov.sa",     "verified": False, "last_checked": "2026-11-28", "status": "unverified"},
            {"type": "ambulance", "number": "997", "region": None, "source": "Saudi Red Crescent", "source_url": "https://www.srca.org.sa",     "verified": False, "last_checked": "2026-11-28", "status": "unverified"},
            {"type": "fire", "number": "998", "region": None, "source": "Saudi Civil Defense", "source_url": "https://www.998.gov.sa",     "verified": False, "last_checked": "2026-11-28", "status": "unverified"},
        ],
    },
    "XX": {
        "country_name_ar": "دولة تجريبية",
        "country_name_en": "Test Country",
        "services": [
            {"type": "ambulance", "number": "999", "region": None, "source": "Unknown", "source_url": None, "verified": False, "last_checked": "2020-01-01", "status": "expired"},
        ],
    },
}


def get_services(country_code, service_type=None):
    country = EMERGENCY_SERVICES.get((country_code or "").upper())
    if not country:
        return None
    svcs = country["services"]
    if service_type:
        svcs = [s for s in svcs if s["type"] == service_type]
    out = []
    for s in svcs:
        if s["status"] == "verified":
            out.append(s)
    return out if out else None
