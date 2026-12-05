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


def test_every_superfamily_has_one_place():
    for name, cls in checklist.CLASSIFICATIONS.items():
        sfs = [sf for _, group in cls["order"] for sf in group]
        assert len(sfs) == len(set(sfs)), name
        assert set(cls["families"].values()) <= set(sfs), name
