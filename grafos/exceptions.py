"""Exceções da biblioteca de grafos."""


class GraphError(Exception):
    """Classe base de todos os erros da biblioteca."""


class InvalidVertexError(GraphError, IndexError):
    """Índice de vértice fora do intervalo [0, numVertices - 1] ou de tipo inválido."""


class SelfLoopError(GraphError, ValueError):
    """Tentativa de inserir um laço (u, u), proibido em grafos simples."""


class EdgeNotFoundError(GraphError, KeyError):
    """Operação que exige uma aresta existente foi chamada para uma aresta inexistente."""

    def __str__(self) -> str:  # KeyError põe a mensagem entre aspas; evitamos isso
        return str(self.args[0]) if self.args else ""


class InvalidWeightError(GraphError, ValueError):
    """Peso que não é um número real finito."""
