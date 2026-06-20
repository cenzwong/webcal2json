from typing import List, Dict, Any, Optional, Union
from datetime import datetime, date
import requests
from icalendar import Calendar
from dateutil import parser as date_parser
from dateutil.tz import tzutc

def parse_webcal_with_filter(
    url: str, 
    start_filter: Optional[Union[str, datetime, date]] = None,
    end_filter: Optional[Union[str, datetime, date]] = None
) -> List[Dict[str, Any]]:
    
    if url.startswith("webcal://"):
        url = url.replace("webcal://", "https://", 1)
        
    # 預先標準化篩選邊界為 datetime 物件，並統一轉為 UTC 時區作安全對比
    def to_utc_datetime(d: Optional[Union[str, datetime, date]]) -> Optional[datetime]:
        if d is None:
            return None
        if isinstance(d, str):
            dt = date_parser.parse(d)
        elif isinstance(d, date) and not isinstance(d, datetime):
            dt = datetime.combine(d, datetime.min.time())
        else:
            dt = d
        # 如果無時區資訊，假設為 UTC（或根據你系統嘅本地時區調整）
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=tzutc())
        else:
            dt = dt.astimezone(tzutc())
        return dt

    utc_start = to_utc_datetime(start_filter)
    utc_end = to_utc_datetime(end_filter)

    response = requests.get(url, headers={"User-Agent": "Calendar-Parser/1.0"}, timeout=15)
    response.raise_for_status()
    
    calendar = Calendar.from_ical(response.content)
    events_list = []
    
    for component in calendar.walk():
        if component.name == "VEVENT":
            dtstart_prop = component.get("dtstart")
            if not dtstart_prop:
                continue  # 無開始時間嘅無效活動直接跳過
                
            event_start = dtstart_prop.dt
            
            # 將活動嘅開始時間標準化為 UTC datetime 以確保對比基準一致
            if isinstance(event_start, date) and not isinstance(event_start, datetime):
                event_dt_utc = datetime.combine(event_start, datetime.min.time()).replace(tzinfo=tzutc())
            else:
                if event_start.tzinfo is None:
                    event_dt_utc = event_start.replace(tzinfo=tzutc())
                else:
                    event_dt_utc = event_start.astimezone(tzutc())
            
            # --- 核心篩選邏輯 ---
            if utc_start and event_dt_utc < utc_start:
                continue
            if utc_end and event_dt_utc > utc_end:
                continue
            # --------------------
            
            # 符合條件，寫入 dict
            event_dict = {
                "summary": str(component.get("summary", "")),
                "description": str(component.get("description", "")),
                "location": str(component.get("location", "")),
                "uid": str(component.get("uid", "")),
                "dtstart": event_start.isoformat(),
                "dtend": component.get("dtend").dt.isoformat() if component.get("dtend") else None,
                "rrule": component.get("rrule").to_ical().decode("utf-8") if component.get("rrule") else None
            }
            events_list.append(event_dict)
            
    return events_list