"""Leftover in-album tag links are removed by postingest, not a separate doctor."""

from __future__ import annotations

import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path

POSTINGEST = Path(__file__).resolve().parent.parent / "postingest"


def _load_postingest() -> object:
    loader = SourceFileLoader("postingest_mod", str(POSTINGEST))
    spec = importlib.util.spec_from_loader("postingest_mod", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def test_drop_leftover_in_album_tag_links_keeps_content_and_library_mirrors(
    tmp_path: Path,
) -> None:
    files = tmp_path / "files"
    album = files / "Simple Minds - Street Fighting Years"
    local_tags = album / "_tags" / "genre"
    local_tags.mkdir(parents=True)
    (local_tags / "rock").write_text("old\n", encoding="ascii")
    (album / "streetfightingyears").symlink_to(
        "../../../_tags/album/streetfightingyears"
    )
    content = album / "01.flac"
    content.symlink_to("../../data/ab/" + ("a" * 64))
    (album / "notes.txt").write_text("keep\n", encoding="ascii")

    library_tags = files / "_tags" / "album" / "streetfightingyears"
    library_tags.mkdir(parents=True)
    decoy = library_tags / "keepme"
    decoy.symlink_to("../../_meta/something")
    (files / "_meta" / album.name).mkdir(parents=True)

    links, trees = _load_postingest().drop_leftover_in_album_tag_links(files)

    assert links == 1
    assert trees == 1
    assert not (album / "streetfightingyears").exists()
    assert not (album / "_tags").exists()
    assert content.is_symlink()
    assert (album / "notes.txt").is_file()
    assert library_tags.is_dir()
    assert decoy.is_symlink()
    assert (files / "_meta" / album.name).is_dir()
