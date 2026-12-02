"""Rotas de usuarios da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_admin, apenas_staff, verificar_token
from ..schemas.usuario import AlterarPasswordIn, ResetPasswordIn, UsuarioIn
from ..auth.rate_limit import limpar_tentativas
from ..models.log_model import registar_log
from ..models.usuario_model import alterar_password, atualizar_usuario, criar_usuario, deletar_usuario, listar_usuarios, obter_usuario_por_email, obter_usuario_por_id, verificar_password

router = APIRouter()

@router.get('/usuarios')
def listar_users(user=Depends(apenas_admin)):
    return listar_usuarios()

@router.get('/usuarios/{id}')
def obter_user(id: int, user=Depends(apenas_staff)):
    u = obter_usuario_por_id(id)
    if not u:
        raise HTTPException(status_code=404, detail="Utilizador não encontrado")
    return u

@router.post('/usuarios', status_code=201)
def criar_user(dados: UsuarioIn, user=Depends(apenas_admin)):
    if not dados.password:
        raise HTTPException(status_code=400, detail="Password obrigatória")
    ok = criar_usuario(dados.nome, dados.email, dados.password, dados.perfil)
    if not ok:
        raise HTTPException(status_code=400, detail="Email já existe")
    registar_log(user["email"], "criar", "usuario", "-", f"Criou utilizador '{dados.nome}' ({dados.email})")
    return {"mensagem": "Utilizador criado com sucesso"}

@router.put('/usuarios/{id}')
def editar_user(id: int, dados: UsuarioIn, user=Depends(apenas_admin)):
    if not obter_usuario_por_id(id):
        raise HTTPException(status_code=404, detail="Utilizador não encontrado")
    ok = atualizar_usuario(id, dados.nome, dados.email, dados.perfil)
    if not ok:
        raise HTTPException(status_code=400, detail="Email já existe noutro utilizador")
    registar_log(user["email"], "editar", "usuario", id, f"Editou utilizador '{dados.nome}'")
    return {"mensagem": "Utilizador atualizado"}

@router.delete('/usuarios/{id}')
def apagar_user(id: int, user=Depends(apenas_admin)):
    u = obter_usuario_por_id(id)
    if not u:
        raise HTTPException(status_code=404, detail="Utilizador não encontrado")
    u_atual = obter_usuario_por_email(user["email"])
    if u_atual and u_atual["id"] == id:
        raise HTTPException(status_code=400, detail="Não podes apagar a tua própria conta")
    deletar_usuario(id)
    registar_log(user["email"], "apagar", "usuario", id, f"Apagou utilizador '{u['nome']}'")
    return {"mensagem": "Utilizador removido"}

@router.put('/usuarios/{id}/password')
def mudar_password(id: int, dados: AlterarPasswordIn, user=Depends(verificar_token)):
    u = obter_usuario_por_id(id)
    if not u:
        raise HTTPException(status_code=404, detail="Utilizador não encontrado")
    # Só o próprio utilizador (ou um admin) pode alterar a password.
    atual = obter_usuario_por_email(user["email"])
    if not atual or (atual["id"] != id and atual["perfil"] != "admin"):
        raise HTTPException(status_code=403, detail="Só podes alterar a tua própria password")
    u_completo = obter_usuario_por_email(u["email"])
    if not verificar_password(dados.password_atual, u_completo["password"]):
        raise HTTPException(status_code=400, detail="Password atual incorreta")
    alterar_password(id, dados.password_nova)
    return {"mensagem": "Password alterada com sucesso"}

@router.put('/usuarios/{id}/reset-password')
def repor_password(id: int, dados: ResetPasswordIn, user=Depends(apenas_admin)):
    """Permite a um admin repor a password de qualquer utilizador sem
    precisar de saber a password atual — para quando alguem se esquece
    e nao ha servidor de email configurado para um fluxo automatico."""
    u = obter_usuario_por_id(id)
    if not u:
        raise HTTPException(status_code=404, detail="Utilizador nao encontrado")
    if len(dados.password_nova) < 4:
        raise HTTPException(status_code=400, detail="A password deve ter pelo menos 4 caracteres")
    alterar_password(id, dados.password_nova)
    limpar_tentativas(u["email"])
    registar_log(
        user["email"], "editar", "usuario", id,
        f"Repos a password de '{u['email']}' (reposicao de administrador)"
    )
    return {"mensagem": "Password reposta com sucesso"}
