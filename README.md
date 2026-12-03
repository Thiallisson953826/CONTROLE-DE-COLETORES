# Controle de Coletores – TDC

Aplicação independente para inventário e acompanhamento operacional de coletores, feita com Python, Streamlit e Supabase.

## Módulos
1. **Coletores**: cadastro com os 15 campos definidos. Todos são obrigatórios; SERIAL é único.
2. **Quantidade usada em cada PDV**: sigla com exatamente três letras maiúsculas e quantidade.
3. **Quantidade geral por modelo**: cadastro de modelo e quantidade. Sugestões: UROVO, ZEBRA, HONEYWELL, HPRT e MOV FEST.
4. **Avariados**: modelo, setor, usuário, matrícula, defeito, conserto (ATT), sucata e observação.
5. **Dashboard**: indicadores e gráficos alimentados pelos registros.
6. **Exportações**: Excel de módulo individual, geral em abas separadas e consolidado em uma única aba.

## 1. Criar um Supabase NOVO
1. Acesse https://supabase.com e crie um projeto separado do Financeiro Pro.
2. Copie a **Project URL** e a chave **anon/public** do novo projeto.
3. No SQL Editor desse novo projeto, execute todo o arquivo `supabase_schema.sql`.
4. Não execute o SQL no projeto do Financeiro Pro.

## 2. Configurar os segredos
Crie `.streamlit/secrets.toml` (não envie esse arquivo ao GitHub):

```toml
[supabase]
url = "https://SEU-PROJETO.supabase.co"
key = "SUA_CHAVE_ANON_PUBLIC"
```

No Streamlit Cloud, configure as mesmas informações em **App → Settings → Secrets**.

## 3. Executar localmente
```bash
pip install -r requirements.txt
streamlit run app.py
```

## 4. Publicar
1. Crie um repositório GitHub novo, por exemplo `controle-coletores-tdc`.
2. Envie os arquivos deste projeto.
3. No Streamlit Community Cloud, crie um app apontando para esse repositório e para `app.py`.
4. Configure os Secrets com a URL e chave do NOVO Supabase.

## Segurança
A configuração SQL inicial deixa RLS desabilitado, adequada apenas para uma primeira versão interna de acesso restrito. Não publique o endereço do app amplamente nem compartilhe a chave. Para múltiplos usuários ou acesso externo, implemente autenticação e políticas RLS antes de liberar o sistema.

## Observações
- O cadastro de coletores exige todos os campos, inclusive DETALHES.
- A data da compra é armazenada como data.
- O SERIAL é único para evitar duplicidade.
- PDV é validado no banco e na aplicação como três letras maiúsculas.
- A quantidade por modelo e por PDV é informada manualmente; não é calculada automaticamente a partir do inventário.
