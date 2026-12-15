"""``ExerciseDB`` : exercice individuel classifié, tagué par domaine du radar (Physique/Technique/Tactique/Mental)."""

from sqlmodel import Field, SQLModel


class ExerciseDB(SQLModel, table=True):
    __tablename__ = "exercise_db"

    id: int | None = Field(default=None, primary_key=True)
    nom: str
    type: str
    domaine_radar: str  # Physique | Technique | Tactique | Mental
    equipement: str = ""
    source: str  # ex. "protocole perso"
    difficulte: int = 3  # 1-5
    cotations_sous_max: int = 0  # k signé (ticket #37) : négatif = N−k, positif = N+k — docs/recherche-calibrage-cotations.md
