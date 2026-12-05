from guaminsects import checklist


def doc(i, authors, year, file="x.pdf", title="T"):
    return {"doc_id": i, "authors": authors, "year": year, "file": file, "title": title,
            "container": "", "citation": ""}


def test_short_authors():
    assert checklist.short_author(doc("a", "Kulzer, H", "1957")) == "Kulzer"
    assert checklist.short_author(doc("b", "Donald Nafus", "2000")) == "Nafus"
    assert checklist.short_author(doc("c", "Yoshimoto, C.M. & Ishii, T", "1965")) == "Yoshimoto & Ishii"
    assert checklist.short_author(doc("d", "Klassen, W., C.F. Brodel & D.A. Fieselmann.", "2002")) \
        == "Klassen et al."
    assert checklist.short_author(
        doc("e", "Evenhuis, N.L., Eldredge, L.G., Arakaki, K.T. & Haines, W.P.", "2010")) == "Evenhuis et al."


def test_same_author_year_gets_letters():
    out = checklist.short_citations([doc("a", "Kaszab, Z.", "1955", title="Samoa"),
                                     doc("b", "Kaszab, Z.", "1955", title="Fiji")])
    assert out == {"b": "Kaszab 1955a", "a": "Kaszab 1955b"}


def test_placeholder_documents_fold_into_the_library_copy():
    docs = {d["doc_id"]: d for d in (
        doc("iom-17-3", "Kulzer, H", "1957"),
        doc("kulzer-1957", "Kulzer", "1957", file="", title="Kulzer 1957 (full citation to be added)"),
        doc("bremer-2014", "Bremer", "2014", file="", title="Bremer 2014 (full citation to be added)"))}
    assert checklist._stubs(docs) == {"kulzer-1957": "iom-17-3"}
