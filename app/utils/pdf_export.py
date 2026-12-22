import hashlib
import os
import struct
import unicodedata


class PdfExporter:
    """Build a password-encrypted PDF export of a user's vault rows."""

    PDF_PADDING = bytes(
        [
            0x28, 0xBF, 0x4E, 0x5E, 0x4E, 0x75, 0x8A, 0x41,
            0x64, 0x00, 0x4E, 0x56, 0xFF, 0xFA, 0x01, 0x08,
            0x2E, 0x2E, 0x00, 0xB6, 0xD0, 0x68, 0x3E, 0x80,
            0x2F, 0x0C, 0xA9, 0xFE, 0x64, 0x53, 0x69, 0x7A,
        ]
    )
    PAGE_WIDTH = 595
    PAGE_HEIGHT = 842
    MARGIN = 40
    ROW_HEIGHT = 17
    TABLE_COLUMNS = (
        ("Record title", 150),
        ("Record type", 105),
        ("Facility", 105),
        ("Record date", 65),
        ("File name", 90),
    )

    @staticmethod
    def _rc4(key, data):
        state = list(range(256))
        j = 0
        key_len = len(key)
        for i in range(256):
            j = (j + state[i] + key[i % key_len]) & 0xFF
            state[i], state[j] = state[j], state[i]
        i = j = 0
        out = bytearray()
        for byte in data:
            i = (i + 1) & 0xFF
            j = (j + state[i]) & 0xFF
            state[i], state[j] = state[j], state[i]
            out.append(byte ^ state[(state[i] + state[j]) & 0xFF])
        return bytes(out)

    @classmethod
    def _pad_password(cls, password):
        raw = (password or "").encode("utf-8")[:32]
        return raw + cls.PDF_PADDING[: 32 - len(raw)]

    @classmethod
    def _owner_value(cls, owner_password, user_password, key_length=16):
        digest = hashlib.md5(cls._pad_password(owner_password)).digest()
        for _ in range(50):
            digest = hashlib.md5(digest).digest()
        key = digest[:key_length]
        value = cls._rc4(key, cls._pad_password(user_password))
        for index in range(1, 20):
            value = cls._rc4(bytes(byte ^ index for byte in key), value)
        return value

    @classmethod
    def _file_key(
        cls, user_password, owner_value, permissions, file_id, key_length=16
    ):
        digest = hashlib.md5(
            cls._pad_password(user_password)
            + owner_value
            + struct.pack("<i", permissions)
            + file_id
        ).digest()
        for _ in range(50):
            digest = hashlib.md5(digest[:key_length]).digest()
        return digest[:key_length]

    @classmethod
    def _user_value(cls, file_key, file_id):
        digest = hashlib.md5(cls.PDF_PADDING + file_id).digest()
        for _ in range(50):
            digest = hashlib.md5(digest).digest()
        value = cls._rc4(file_key, digest)
        for index in range(1, 20):
            value = cls._rc4(bytes(byte ^ index for byte in file_key), value)
        return value + os.urandom(16)

    @staticmethod
    def _object_key(file_key, object_number):
        extra = struct.pack("<I", object_number)[:3] + b"\x00\x00"
        digest = hashlib.md5(file_key + extra).digest()
        return digest[: min(len(file_key) + 5, 16)]

    @staticmethod
    def _ascii(value, max_chars):
        text = "" if value is None else str(value)
        text = (
            unicodedata.normalize("NFKD", text)
            .encode("ascii", "replace")
            .decode("ascii")
        )
        text = " ".join(text.split())
        if len(text) > max_chars:
            text = text[: max_chars - 2].rstrip() + ".."
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    @classmethod
    def _text_command(cls, font, size, x, y, text, max_chars=120):
        return (
            f"BT /{font} {size} Tf 1 0 0 1 {x} {y} Tm "
            f"({cls._ascii(text, max_chars)}) Tj ET\n"
        )

    @staticmethod
    def _line_command(x1, y1, x2, y2):
        return f"0.82 0.86 0.92 RG 0.7 w {x1} {y1} m {x2} {y2} l S\n"

    @classmethod
    def _build_page_streams(
        cls,
        patient_name,
        patient_identifier,
        generated_at,
        exported_by,
        date_from,
        date_to,
        selection_note,
        headers,
        rows,
    ):
        pages = []
        columns = cls.TABLE_COLUMNS
        header_font = 8.5
        row_font = 8
        margin = cls.MARGIN
        page_width = cls.PAGE_WIDTH

        def start_page(first):
            commands = []
            y = cls.PAGE_HEIGHT - margin
            if first:
                commands.append(
                    cls._text_command(
                        "F2", 16, margin, y - 6, "MediLink Vault Records Export", 70
                    )
                )
                y -= 24
                commands.append(
                    cls._text_command(
                        "F2", 10, margin, y, f"Patient: {patient_name}", 90
                    )
                )
                y -= 14
                commands.append(
                    cls._text_command(
                        "F1",
                        9.5,
                        margin,
                        y,
                        f"Patient identifier: {patient_identifier}",
                        90,
                    )
                )
                y -= 13
                commands.append(
                    cls._text_command("F1", 9.5, margin, y, f"Generated: {generated_at}", 90)
                )
                y -= 13
                commands.append(
                    cls._text_command(
                        "F1", 9.5, margin, y, f"Exported by: {exported_by}", 90
                    )
                )
                y -= 13
            else:
                commands.append(
                    cls._text_command(
                        "F2",
                        12,
                        margin,
                        y - 4,
                        "MediLink Vault Records Export (continued)",
                        80,
                    )
                )
                y -= 18
                commands.append(
                    cls._text_command(
                        "F1",
                        9,
                        margin,
                        y,
                        f"Patient: {patient_name} | Patient identifier: "
                        f"{patient_identifier} | Generated: {generated_at}",
                        140,
                    )
                )
                y -= 14

            range_text = "All dates"
            if date_from or date_to:
                range_text = f"{date_from or 'earliest'} to {date_to or 'latest'}"
            commands.append(
                cls._text_command(
                    "F1", 9, margin, y, f"Date range: {range_text} | {selection_note}", 140
                )
            )
            y -= 20
            x = margin
            for header, width in columns:
                commands.append(
                    cls._text_command(
                        "F2", header_font, x, y, header, int(width / 4.8)
                    )
                )
                x += width
            commands.append(
                cls._line_command(margin, y - 4, page_width - margin, y - 4)
            )
            return commands, y - 19

        commands, y = start_page(True)
        for row in rows:
            if y < margin + 20:
                pages.append("".join(commands).encode("latin-1"))
                commands, y = start_page(False)
            x = margin
            for value, (_header, width) in zip(row, columns):
                commands.append(
                    cls._text_command("F1", row_font, x, y, value, int(width / 4.4))
                )
                x += width
            commands.append(
                cls._line_command(margin, y - 5, page_width - margin, y - 5)
            )
            y -= cls.ROW_HEIGHT
        pages.append("".join(commands).encode("latin-1"))
        return pages

    @classmethod
    def build_encrypted_pdf(
        cls,
        password,
        *,
        patient_name,
        patient_identifier,
        generated_at,
        exported_by,
        rows,
        date_from="",
        date_to="",
        selection_note="",
    ):
        headers = [header for header, _width in cls.TABLE_COLUMNS]
        page_streams = cls._build_page_streams(
            patient_name,
            patient_identifier,
            generated_at,
            exported_by,
            date_from,
            date_to,
            selection_note,
            headers,
            rows,
        )
        page_count = len(page_streams)
        encryption_object = 5 + page_count * 2
        total_objects = encryption_object
        file_id = os.urandom(16)
        permissions = -4

        owner_value = cls._owner_value(password, password)
        file_key = cls._file_key(password, owner_value, permissions, file_id)
        user_value = cls._user_value(file_key, file_id)

        objects = {}
        objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
        kids = " ".join(f"{5 + index * 2} 0 R" for index in range(page_count))
        objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {page_count} >>".encode(
            "ascii"
        )
        objects[3] = (
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
            b"/Encoding /WinAnsiEncoding >>"
        )
        objects[4] = (
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
            b"/Encoding /WinAnsiEncoding >>"
        )
        for index, stream in enumerate(page_streams):
            page_object = 5 + index * 2
            content_object = page_object + 1
            cipher = cls._rc4(cls._object_key(file_key, content_object), stream)
            objects[page_object] = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox "
                f"[0 0 {cls.PAGE_WIDTH} {cls.PAGE_HEIGHT}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                f"/Contents {content_object} 0 R >>"
            ).encode("ascii")
            objects[content_object] = (
                f"<< /Length {len(cipher)} >>\nstream\n".encode("ascii")
                + cipher
                + b"\nendstream"
            )
        objects[encryption_object] = (
            f"<< /Filter /Standard /V 2 /R 3 /Length 128 /P {permissions} "
            f"/O <{owner_value.hex()}> /U <{user_value.hex()}> >>"
        ).encode("ascii")

        output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = {}
        for number in range(1, total_objects + 1):
            offsets[number] = len(output)
            output += f"{number} 0 obj\n".encode("ascii")
            output += objects[number]
            output += b"\nendobj\n"

        xref_position = len(output)
        output += f"xref\n0 {total_objects + 1}\n".encode("ascii")
        output += b"0000000000 65535 f \n"
        for number in range(1, total_objects + 1):
            output += f"{offsets[number]:010d} 00000 n \n".encode("ascii")
        file_id_hex = file_id.hex()
        output += (
            f"trailer\n<< /Size {total_objects + 1} /Root 1 0 R "
            f"/Encrypt {encryption_object} 0 R "
            f"/ID [<{file_id_hex}> <{file_id_hex}>] >>\n"
            f"startxref\n{xref_position}\n%%EOF\n"
        ).encode("ascii")
        return bytes(output)


PDF_PADDING = PdfExporter.PDF_PADDING
PAGE_WIDTH = PdfExporter.PAGE_WIDTH
PAGE_HEIGHT = PdfExporter.PAGE_HEIGHT
MARGIN = PdfExporter.MARGIN
ROW_HEIGHT = PdfExporter.ROW_HEIGHT
TABLE_COLUMNS = PdfExporter.TABLE_COLUMNS
_rc4 = PdfExporter._rc4
_pad_password = PdfExporter._pad_password
_owner_value = PdfExporter._owner_value
_file_key = PdfExporter._file_key
_user_value = PdfExporter._user_value
_object_key = PdfExporter._object_key
_ascii = PdfExporter._ascii
_text_command = PdfExporter._text_command
_line_command = PdfExporter._line_command
_build_page_streams = PdfExporter._build_page_streams
build_encrypted_pdf = PdfExporter.build_encrypted_pdf
