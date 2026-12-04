from pathlib import Path
import textwrap

source=Path(__file__).with_name("manual_politicas_demo.md").read_text(encoding="utf-8")
pages=[]
section="Introducción"
section_number=0
page_lines=[]
for paragraph in source.splitlines():
    if paragraph.startswith("## "):
        if section_number:
            pages.append((section,page_lines))
            page_lines=[]
        section_number+=1
        section=paragraph[3:].strip()
        page_lines.append(("section",f"{section_number}. {section}"))
    elif paragraph.startswith("# "):
        page_lines.append(("title",paragraph[2:].strip()))
    elif paragraph:
        page_lines.append(("body",paragraph.replace("**","")))
    else:
        page_lines.append(("blank",""))
if page_lines:
    pages.append((section,page_lines))

if not pages:
    raise ValueError("El Markdown no contiene contenido para generar el PDF.")

styles={
    "title":("F2",18,22,28),
    "section":("F2",14,18,52),
    "body":("F1",10,13,50),
    "blank":(None,0,7,0),
}
objects=[
    b"<< /Type /Catalog /Pages 2 0 R >>",
    None,
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
]
page_ids=[]
for section_name,page_content in pages:
    commands=[]
    y=790
    for kind,text in page_content:
        font,size,leading,width=styles[kind]
        if kind=="blank":
            y-=leading
            if y<50:
                raise ValueError(f"El bloque '{section_name}' excede el área imprimible de una página.")
            continue
        wrapped=textwrap.wrap(text,width=width) or [""]
        for line in wrapped:
            if y-(size*0.25)<50:
                raise ValueError(f"El bloque '{section_name}' excede el área imprimible de una página.")
            clean=line.replace("\\","\\\\").replace("(","\\(").replace(")","\\)")
            commands.append(f"BT /{font} {size} Tf 50 {y:.2f} Td ({clean}) Tj ET")
            y-=leading
    payload=("\n".join(commands)+"\n").encode("latin-1",errors="strict")
    page_id=len(objects)+1
    content_id=page_id+1
    page_ids.append(page_id)
    objects.append(
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
        f"/Contents {content_id} 0 R >>".encode("ascii")
    )
    objects.append(
        b"<< /Length "+str(len(payload)).encode("ascii")+b" >>\nstream\n"
        +payload+b"endstream"
    )

objects[1]=(
    f"<< /Type /Pages /Kids [{' '.join(f'{page_id} 0 R' for page_id in page_ids)}] "
    f"/Count {len(page_ids)} >>"
).encode("ascii")
out=bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
offsets=[0]
for number,obj in enumerate(objects,1):
    offsets.append(len(out))
    out.extend(f"{number} 0 obj\n".encode("ascii")+obj+b"\nendobj\n")
xref=len(out)
out.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode("ascii"))
for offset in offsets[1:]:
    out.extend(f"{offset:010} 00000 n \n".encode("ascii"))
out.extend(
    f"trailer << /Size {len(objects)+1} /Root 1 0 R >>\n"
    f"startxref\n{xref}\n%%EOF\n".encode("ascii")
)
Path(__file__).with_name("manual_politicas_demo.pdf").write_bytes(out)
