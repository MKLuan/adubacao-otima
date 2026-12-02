"""Exceções de negócio: erros previstos, com mensagem clara para o usuário."""


class ErroDeNegocio(ValueError):
    """Entrada ou uso inválido previsto. Vira resposta HTTP 422 com mensagem."""


class NaoEncontrado(ErroDeNegocio):
    """Recurso inexistente. Vira resposta HTTP 404."""
