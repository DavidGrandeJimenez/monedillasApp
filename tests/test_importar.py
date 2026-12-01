"""Importación completa sobre un Excel pequeño hecho aquí, con banderas, fotos e hipervínculos."""
import pytest

from monedas import db, excel
from monedas.importar_excel import guardar


def test_lee_el_excel(libro_excel):
    libro = excel.leer(str(libro_excel))
    assert libro.ignoradas == ["Euro"]
    assert [(g.nombre, g.pais, g.continente, bool(g.bandera)) for g in libro.grupos] == [
        ("Alemania Occidental", "Alemania", "Europa", True),
        ("Reino de Italia", "Italia", "Europa", True),
    ]
    marco, pfennig, centesimi = libro.monedas
    assert [(u.anio, u.ceca, u.ceca_nombre) for u in marco.unidades] == [(1950, "F", "Stuttgart"), (1984, "J", "Hamburgo")]
    assert marco.numista_id == 300 and marco.imagen
    assert pfennig.numista_id == 1000 and pfennig.titulo == "10 pfennig G (1966)"
    assert centesimi.unidades[0].monarca == "Víctor Manuel III"
    assert centesimi.notas == ["Réplica de la FNMT"]


def test_guarda_en_la_base_de_datos(libro_excel, tmp_path):
    conn = db.conectar(tmp_path / "t.db")
    carpeta = tmp_path / "imagenes"
    libro = excel.leer(str(libro_excel))

    recuentos = guardar(libro, str(libro_excel), conn, carpeta)

    assert recuentos == {"categorias": 1, "paises": 2, "grupos": 2, "monedas": 3, "unidades": 4, "imagenes": 5}
    assert len(list(carpeta.glob("*-m.webp"))) == 5 and len(list(carpeta.glob("*.webp"))) == 10
    fila = conn.execute("""SELECT m.titulo, g.nombre AS grupo, p.nombre AS pais, m.notas, m.es_replica
                           FROM monedas m JOIN grupos g ON g.id = m.grupo_id JOIN paises p ON p.id = g.pais_id
                           WHERE m.titulo LIKE '%Centesimi%'""").fetchone()
    assert dict(fila) == {"titulo": "Victor Emmanuel III: 5 Centesimi (1921)", "grupo": "Reino de Italia",
                          "pais": "Italia", "notas": "Réplica de la FNMT", "es_replica": 1}

    with pytest.raises(SystemExit):
        guardar(libro, str(libro_excel), conn, carpeta)
    assert guardar(libro, str(libro_excel), conn, carpeta, reemplazar=True)["monedas"] == 3


def test_migraciones_idempotentes(tmp_path):
    db.conectar(tmp_path / "t.db").close()
    conn = db.conectar(tmp_path / "t.db")
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(db.MIGRACIONES)
