from pathlib import Path
import textwrap

source=Path(__file__).with_name("manual_politicas_demo.md").read_text(encoding="utf-8")
lines=[]
for paragraph in source.splitlines():
    lines.extend(textwrap.wrap(paragraph, 88) or [""])
pages=[lines[i:i+48] for i in range(0,len(lines),48)]
objects=[b"<< /Type /Catalog /Pages 2 0 R >>", None,
         b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
page_ids=[]
for page_lines in pages:
    page_id=len(objects)+1; content_id=page_id+1; page_ids.append(page_id)
    stream="BT /F1 10 Tf 50 790 Td 14 TL\n"
    for line in page_lines:
        clean=line.replace("\\","\\\\").replace("(","\\(").replace(")","\\)")
        stream+=f"({clean}) Tj T*\n"
    stream+="ET"
    payload=stream.encode("latin-1",errors="strict")
    objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>".encode())
    objects.append(b"<< /Length "+str(len(payload)).encode()+b" >>\nstream\n"+payload+b"\nendstream")
objects[1]=(f"<< /Type /Pages /Kids [{' '.join(f'{i} 0 R' for i in page_ids)}] /Count {len(page_ids)} >>").encode()
out=bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"); offsets=[0]
for i,obj in enumerate(objects,1):
    offsets.append(len(out)); out.extend(f"{i} 0 obj\n".encode()+obj+b"\nendobj\n")
xref=len(out); out.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
for offset in offsets[1:]: out.extend(f"{offset:010} 00000 n \n".encode())
out.extend(f"trailer << /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
Path(__file__).with_name("manual_politicas_demo.pdf").write_bytes(out)
