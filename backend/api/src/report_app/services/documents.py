from ..core import (
    inside,
    sha,
)
from ..persistence import (
    connection,
    many,
)


class Documents:
    def register_roots(self, roots):
        # Only a local CLI invocation can extend the list of permitted roots.
        roots = [p.resolve(strict=True) for p in roots]
        if any(not p.is_dir() and p.suffix.lower() != ".pdf" for p in roots):
            raise ValueError("Chọn thư mục hoặc PDF")
        with connection(self.s, True) as db:
            db.executemany(
                "insert or ignore into pdf_roots values(?)", [(self.s.stored_path(p),) for p in roots]
            )
        self.s.pdf_roots.extend(p for p in roots if p not in self.s.pdf_roots)

    def register(self, paths):
        items = []
        for file in paths:
            p = inside(file, self.s.pdf_roots)
            if not p.is_file() or p.suffix.lower() != ".pdf":
                continue
            stat = p.stat()
            items.append((self.s.stored_path(p), sha(p), stat.st_size, stat.st_mtime_ns))
        with connection(self.s, True) as db:
            db.executemany("insert or replace into pdfs values(?,?,?,?)", items)
        return len(items)

    def find_pdf(self, p):
        h = p["sha"]
        with connection(self.s) as db:
            candidates = [v["path"] for v in many(db, "select path from pdfs where sha=?", h)]
        # A receipt can retain a historical PDF location. Only read registered roots.
        original = self.s.data_path(p["original"])
        paths = [self.s.data_path(item) for item in candidates]
        paths.extend(root / original.name for root in self.s.pdf_roots)
        if any(original.is_relative_to(root) for root in self.s.pdf_roots):
            paths.append(original)
        for path in dict.fromkeys(paths):
            try:
                file = inside(path, self.s.pdf_roots)
                st = file.stat()
                key = (str(file), st.st_size, st.st_mtime_ns, st.st_ctime_ns)
                if key not in self.pdf_cache:
                    self.pdf_cache[key] = sha(file)
                if self.pdf_cache[key] == h:
                    return file
            except (ValueError, OSError):
                continue
        return None
