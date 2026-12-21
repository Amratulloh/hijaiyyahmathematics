"""English presentation of shared mathematics tabs, without changing their logic."""

from hijaiyyah.gui.tabs.five_fields import FiveFieldsTab
from hijaiyyah.gui.tabs.theorems import TheoremTab
from hijaiyyah.gui.widgets import OutputWriter


def english(text: str) -> str:
    return (
        text.replace("Bab ", "Chapter ")
        .replace("METRIK-VEKTORIAL", "VECTOR METRICS")
        .replace("metrik-vektorial", "vector metric")
        .replace("Matematika Hijaiyyah", "Hijaiyyah Mathematics")
    )


class EnglishOutput(OutputWriter):
    def write(self, text: str, tag: str = "") -> None:
        super().write(english(text), tag)


class EnglishFields(FiveFieldsTab):
    def _show_welcome(self):
        if self._text is not None:
            self._out = EnglishOutput(self._text)
        super()._show_welcome()


class EnglishTheorems(TheoremTab):
    def _build_theorem_list(self):
        items = super()._build_theorem_list()
        for item in items:
            item.ref = english(item.ref)
            item.chapter = english(item.chapter)
        return items

    def _show_welcome(self):
        if self._text is not None:
            self._out = EnglishOutput(self._text)
        super()._show_welcome()
