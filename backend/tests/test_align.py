from pathlib import Path

from PIL import Image

from billdecoder.pipeline import align_to_images


def test_align_uses_real_images_and_template_questions(tmp_path: Path):
    for n in ("KESC_0004.png", "LESCO_0005.jpg"):
        Image.new("RGB", (5, 5)).save(tmp_path / n)
    l1 = [{"bill_id": "X_0001", "json": ""}]
    l2 = [{"bill_id": b, "question_id": f"Q{i}", "question": f"q{i}", "answer": ""}
          for b in ("X_0001", "X_0002") for i in (1, 2)]
    n1, n2 = align_to_images(tmp_path, l1, l2)
    assert [r["bill_id"] for r in n1] == ["KESC_0004", "LESCO_0005"]
    assert len(n2) == 4 and [r["question_id"] for r in n2[:2]] == ["Q1", "Q2"]