-- BANCO EXCLUSIVO: CONTROLE DE COLETORES TDC
-- Execute este script no SQL Editor de um NOVO projeto Supabase.
-- Não execute no projeto usado pelo Financeiro Pro.

create extension if not exists pgcrypto;

create table if not exists public.coletores (
    id uuid primary key default gen_random_uuid(),
    serial text not null unique,
    situacao text not null,
    usuario_novo text not null,
    usuario_antigo text not null,
    funcao text not null,
    galpao_setor text not null,
    modelo text not null,
    fabricante text not null,
    numero_coletor text not null,
    finalidade text not null,
    fornecedor text not null,
    data_compra date not null,
    nota_fiscal text not null,
    status text not null,
    detalhes text not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.quantidade_pdv (
    id uuid primary key default gen_random_uuid(),
    pdv varchar(3) not null unique check (pdv ~ '^[A-Z]{3}$'),
    quantidade integer not null check (quantidade >= 0),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.quantidade_modelo (
    id uuid primary key default gen_random_uuid(),
    modelo text not null unique,
    quantidade integer not null check (quantidade >= 0),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.avariados (
    id uuid primary key default gen_random_uuid(),
    modelo text not null,
    setor text not null,
    usuario text not null,
    matricula_usuario text not null,
    onde_defeito text not null,
    tem_conserto_att text not null,
    sucata text not null check (sucata in ('SIM','NÃO')),
    observacao text not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists idx_coletores_modelo on public.coletores(modelo);
create index if not exists idx_coletores_status on public.coletores(status);
create index if not exists idx_coletores_setor on public.coletores(galpao_setor);
create index if not exists idx_avariados_setor on public.avariados(setor);

-- Para uso interno controlado, esta primeira versão usa a chave anon/public
-- com RLS desabilitado. Restrinja o acesso ao projeto e NÃO compartilhe a chave.
-- Se houver mais usuários ou exposição pública, configurar autenticação e RLS
-- antes de publicar para uso amplo.
alter table public.coletores disable row level security;
alter table public.quantidade_pdv disable row level security;
alter table public.quantidade_modelo disable row level security;
alter table public.avariados disable row level security;
