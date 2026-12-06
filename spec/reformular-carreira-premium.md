# Plano: Reformular Página de Carreira Pública (Design Premium)

Reformular `templates/public/carreira.html` com design de alto nível, mantendo a identidade da empresa e melhorando a experiência do candidato.

---

## Diretrizes de Design

- **Vibe**: "Soft Structuralism" (fundo claro prateado, tipografia bold, componentes flutuantes e arejados) com toques da marca da empresa
- **Layout**: "Asymmetrical Bento" — grid assimétrico de cards de tamanhos variados
- **Anti-padrões**: Sem grids simétricos de 3 colunas, sem sombras escuras, sem layouts centralizados genéricos
- **Fontes**: Manter Inter (já usado no `base.html`), mas usar peso mais fino e tracking mais aberto para display
- **Ícones**: Usar FontAwesome regular/light (já existente no projeto), consistente com o resto

---

## Seções da Página

### 1. Hero Section (Full-width)

| Elemento | Descrição |
|---|---|
| Banner de fundo | Ocupa largura total, altura `min-h-[70dvh]`, com overlay gradiente escuro |
| Logo | Circular, com borda sutil e sombra, posicionado centralmente ou alinhado |
| Nome | Display grande (`text-6xl`), tracking-tighter |
| Setor/Porte/Local | Badges minimalistas |
| CTA | Botão "Candidatar-se" que scrola suavemente para as vagas |

### 2. Grid Principal (Bento Assimétrico)

```
Desktop (lg):
┌─────────────────────────────────┬──────────┐
│  Sobre Nós (col-span-2)         │  CTA     │
│  texto em colunas               │  bloco   │
│                                 │          │
├─────────────────────────────────┤──────────┤
│  Vagas Abertas (col-span-2)     │  Redes   │
│  lista de cards                 │  Sociais │
│  com hover efeito               │          │
└─────────────────────────────────┴──────────┘
```

### 3. Card de Vaga (Double-Bezel)

- Outer shell: borda sutil, padding `p-1`, border-radius grande
- Inner core: fundo branco, `shadow-sm`, border-radius interno calculado
- Hover: escala sutil, borda com cor primária, seta animada

### 4. Micro-interações

- Fade-up ao scroll (CSS animation)
- Cards com `group-hover` para animar seta e borda
- Botões com `active:scale-[0.98]` para feedback tátil
- Transições com `cubic-bezier(0.16, 1, 0.3, 1)`

### 5. Seções de Detalhe

- "Sobre nós" com texto em duas colunas no desktop
- Sidebar: CTA "Quer fazer parte do time?" + Redes Sociais
- Empty state estilizado para vagas

---

## Etapas

1. Reescrever `templates/public/carreira.html` com novo layout
   - Hero com banner/imagem de fundo e overlay
   - Grid assimétrico (2/3 + 1/3)
   - Cards de vaga com efeito double-bezel
   - Animações de entrada (fade-up via CSS)
   - Sidebar com CTA e redes sociais
2. Verificar se `template/public/vagas.html` e `vaga.html` continuam funcionando
3. Testar responsividade mobile (collapse para single-column)
