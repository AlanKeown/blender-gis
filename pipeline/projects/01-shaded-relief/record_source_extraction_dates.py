"""Record source TIFF Modified properties as extraction dates, as confirmed by the user.

python record_source_extraction_dates.py ELEVATION_SOURCE_ROOT OUTPUT_JSON
Reads timestamps without altering the source files. Dates use Australia/Sydney.
"""
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo


def record_source_extraction_dates(source_root, output_path):
    root=Path(source_root);output=Path(output_path)
    zone=ZoneInfo("Australia/Sydney")
    files=[];groups=defaultdict(list)
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in (".tif",".tiff"):continue
        stat=path.stat()
        utc=datetime.fromtimestamp(stat.st_mtime,timezone.utc)
        local=utc.astimezone(zone)
        relative=path.relative_to(root).as_posix()
        parts=path.relative_to(root).parts
        custodian="Geoscience Australia" if "Federal Government - Geoscience Australia" in parts else "NSW Spatial Services"
        group="/".join(parts[:3] if custodian=="Geoscience Australia" else parts[:4])
        item={"path":relative,"custodian":custodian,"size_bytes":stat.st_size,
              "modified_time_ns":stat.st_mtime_ns,"modified_utc":utc.isoformat(timespec="microseconds"),
              "modified_australia_sydney":local.isoformat(timespec="microseconds"),
              "extraction_date":local.date().isoformat()}
        files.append(item);groups[group].append(item)
    assert files
    summary={name:{"file_count":len(items),"dates":sorted({i["extraction_date"] for i in items}),
        "earliest_modified":min(i["modified_australia_sydney"] for i in items),
        "latest_modified":max(i["modified_australia_sydney"] for i in items)} for name,items in groups.items()}
    report={"property":"Source TIFF filesystem Modified / Date modified",
        "interpretation":"User confirmed this property supplies the source extraction date",
        "timezone":"Australia/Sydney","file_count":len(files),"groups":summary,"files":files}
    output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return report


if __name__=="__main__":
    report=record_source_extraction_dates(sys.argv[1],sys.argv[2])
    print(json.dumps({"file_count":report["file_count"],"groups":report["groups"]},indent=2))
