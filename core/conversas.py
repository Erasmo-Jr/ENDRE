"""Guarda as conversas do ENDRE num banco SQLite local (data/endre.db).

É a memória das conversas da interface: cada conversa tem um título e uma
lista de mensagens (suas e do ENDRE), igual ao histórico lateral do
ChatGPT/Claude. Tudo fica no seu computador; a pasta data/ fica fora do Git.
"""

import re
import sqlite3
from datetime import datetime
from pathlib import Path

# data/ fica na raiz do projeto, ao lado de main.py
CAMINHO_PADRAO = Path(__file__).resolve().parent.parent / "data" / "endre.db"


def _agora():
    return datetime.now().isoformat(timespec="seconds")


class Conversas:
    def __init__(self, caminho=None):
        self.caminho = Path(caminho) if caminho else CAMINHO_PADRAO
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with self._conectar() as banco:
            banco.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    titulo TEXT NOT NULL,
                    criada_em TEXT NOT NULL,
                    atualizada_em TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS mensagens (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversa_id INTEGER NOT NULL REFERENCES conversas(id) ON DELETE CASCADE,
                    papel TEXT NOT NULL,
                    conteudo TEXT NOT NULL,
                    modelo TEXT,
                    criada_em TEXT NOT NULL
                );
                """
            )

    def _conectar(self):
        banco = sqlite3.connect(self.caminho)
        banco.row_factory = sqlite3.Row
        banco.execute("PRAGMA foreign_keys = ON")
        return banco

    def criar(self, titulo="Nova conversa"):
        agora = _agora()
        with self._conectar() as banco:
            cursor = banco.execute(
                "INSERT INTO conversas (titulo, criada_em, atualizada_em) VALUES (?, ?, ?)",
                (titulo, agora, agora),
            )
            conversa_id = cursor.lastrowid
        return self.obter(conversa_id)

    def listar(self):
        """Conversas da mais recente para a mais antiga, para a barra lateral."""
        with self._conectar() as banco:
            linhas = banco.execute(
                "SELECT id, titulo, criada_em, atualizada_em FROM conversas "
                "ORDER BY atualizada_em DESC, id DESC"
            ).fetchall()
        return [dict(linha) for linha in linhas]

    def obter(self, conversa_id):
        with self._conectar() as banco:
            conversa = banco.execute(
                "SELECT id, titulo, criada_em, atualizada_em FROM conversas WHERE id = ?",
                (conversa_id,),
            ).fetchone()
            if conversa is None:
                return None
            mensagens = banco.execute(
                "SELECT id, papel, conteudo, modelo, criada_em FROM mensagens "
                "WHERE conversa_id = ? ORDER BY id",
                (conversa_id,),
            ).fetchall()
        resultado = dict(conversa)
        resultado["mensagens"] = [dict(mensagem) for mensagem in mensagens]
        return resultado

    def adicionar_mensagem(self, conversa_id, papel, conteudo, modelo=None):
        """Grava uma mensagem. A primeira mensagem sua vira o título da conversa."""
        agora = _agora()
        with self._conectar() as banco:
            banco.execute(
                "INSERT INTO mensagens (conversa_id, papel, conteudo, modelo, criada_em) "
                "VALUES (?, ?, ?, ?, ?)",
                (conversa_id, papel, conteudo, modelo, agora),
            )
            banco.execute(
                "UPDATE conversas SET atualizada_em = ? WHERE id = ?",
                (agora, conversa_id),
            )
            if papel == "user":
                banco.execute(
                    "UPDATE conversas SET titulo = ? WHERE id = ? AND titulo = 'Nova conversa'",
                    (
                        re.sub(r"\s*📎.*$", "", conteudo.strip().replace("\n", " "))[:48]
                        or "Conversa com anexo",
                        conversa_id,
                    ),
                )

    def renomear(self, conversa_id, titulo):
        with self._conectar() as banco:
            banco.execute(
                "UPDATE conversas SET titulo = ? WHERE id = ?",
                (titulo.strip()[:80], conversa_id),
            )
        return self.obter(conversa_id)

    def apagar(self, conversa_id):
        with self._conectar() as banco:
            banco.execute("DELETE FROM conversas WHERE id = ?", (conversa_id,))
