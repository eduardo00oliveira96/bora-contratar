# Plano: Botão WhatsApp com Pré-visualização para RH

Adicionar um botão WhatsApp na tela de progresso do candidato que abre um modal
com a mensagem pré-formatada, permitindo que o RH revise e edite antes de enviar
via `wa.me`.

---

## Fluxo do Usuário

```
[Tela de Progresso do Candidato]
         │
         │  RH clica no ícone WhatsApp
         ▼
┌─────────────────────────────────────┐
│  Modal de Pré-visualização          │
│                                     │
│  ┌─────────────────────────────────┐│
│  │ Oi, João, tudo bem por aí?     ││
│  │                                 ││
│  │ Passando para avisar que        ││
│  │ adoramos o seu currículo e      ││
│  │ você avançou para a etapa de    ││
│  │ entrevistas para a vaga de      ││
│  │ Analista DevOps! 🚀            ││
│  │                                 ││
│  │ Reservamos um horário para      ││
│  │ bater um papo no dia            ││
│  │ 2026-07-15, às 14:30.          ││
│  │              ...                ││
│  └─────────────────────────────────┘│
│                                     │
│     [Cancelar]    [Enviar WhatsApp] │
└─────────────────────────────────────┘
         │
         │  RH clica "Enviar WhatsApp"
         ▼
  https://wa.me/5547999999999?text=...
         │
         ▼
  [WhatsApp Web abre em nova aba]
```

---

## Arquivos Envolvidos

| Arquivo | Ação |
|---|---|
| `templates/admin/entrevistas/candidato.html` | **Modificado** — adicionar botão + modal |
| Nenhum outro | Modelos, rotas, migrations intactos |

---

## Etapas de Implementação

### 1. Botão WhatsApp (linha 143)

Substituir o ícone de telefone para incluir um botão WhatsApp ao lado:

**Antes:**
```html
<p class="text-sm text-slate-600 dark:text-slate-400">
  <i class="fa-regular fa-phone mr-2 w-4 text-center"></i>
  {{ candidato.telefone or '—' }}
</p>
```

**Depois:**
```html
<p class="text-sm text-slate-600 dark:text-slate-400">
  <i class="fa-regular fa-phone mr-2 w-4 text-center"></i>
  {{ candidato.telefone or '—' }}
  {% if candidato.telefone and etapa_atual and etapa_atual.agendado_para %}
  <button onclick="openModalWhatsApp(
    '{{ candidato.telefone|replace('(', '')|replace(')', '')|replace(' ', '')|replace('-', '')|replace('+', '') }}',
    '{{ candidato.nome }}',
    '{{ (vaga.titulo if vaga else candidato.titulo_vaga)|e }}',
    '{{ etapa_atual.agendado_para[:10] }}',
    '{{ etapa_atual.agendado_para[11:16] }}'
  )" class="text-emerald-500 hover:text-emerald-600 ml-2 transition-colors"
     title="Enviar WhatsApp">
    <i class="fa-brands fa-whatsapp"></i>
  </button>
  {% endif %}
</p>
```

### 2. Modal de Pré-visualização (final do template)

Seguindo o padrão **Style A** já usado em `solicitacoes.html`:

```html
<!-- Modal WhatsApp -->
<div id="modal-whatsapp"
     class="fixed inset-0 z-50 hidden flex items-center justify-center bg-black/50"
     onclick="if(event.target===this)closeModalWhatsApp()">

  <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-xl
              border border-slate-200 dark:border-slate-700
              p-6 max-w-lg w-full mx-4"
       onclick="event.stopPropagation()">

    <!-- Header -->
    <div class="flex items-center gap-3 mb-4">
      <div class="w-10 h-10 rounded-full bg-emerald-100
                  dark:bg-emerald-900/40 flex items-center justify-center">
        <i class="fa-brands fa-whatsapp text-emerald-600
                  dark:text-emerald-400 text-lg"></i>
      </div>
      <div>
        <h3 class="text-lg font-bold text-slate-900 dark:text-white">
          Enviar WhatsApp
        </h3>
        <p class="text-sm text-slate-500 dark:text-slate-400">
          Revise e edite a mensagem antes de enviar
        </p>
      </div>
    </div>

    <!-- Textarea editável -->
    <div class="mb-4">
      <textarea id="whatsapp-mensagem" rows="8"
        class="w-full px-4 py-3 border border-slate-300
               dark:border-slate-600 rounded-lg bg-white dark:bg-slate-900
               text-slate-900 dark:text-white text-sm
               focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500
               outline-none transition-all resize-y">Oi, {{ candidato.nome }}, tudo bem por aí?

Passando para avisar que adoramos o seu currículo e você avançou para a etapa de entrevistas para a vaga de {{ vaga.titulo if vaga else candidato.titulo_vaga }}! 🚀

Reservamos um horário para bater um papo no dia {{ etapa_atual.agendado_para[:10] }}, às {{ etapa_atual.agendado_para[11:16] }}.

Esse horário funciona para você? Se precisar ajustar, é só me avisar por aqui. Aguardo sua confirmação!</textarea>
    </div>

    <input type="hidden" id="whatsapp-telefone" value="">

    <!-- Footer -->
    <div class="flex justify-end gap-3">
      <button type="button" onclick="closeModalWhatsApp()"
        class="bg-white dark:bg-slate-800 border border-slate-300
               dark:border-slate-600 text-slate-700 dark:text-slate-300
               hover:bg-slate-50 dark:hover:bg-slate-700
               font-medium py-2 px-4 rounded-lg transition-colors text-sm">
        Cancelar
      </button>
      <button type="button" onclick="enviarWhatsApp()"
        class="bg-emerald-600 hover:bg-emerald-700 text-white
               font-medium py-2 px-4 rounded-lg transition-colors
               text-sm flex items-center gap-2">
        <i class="fa-brands fa-whatsapp"></i> Enviar WhatsApp
      </button>
    </div>
  </div>
</div>
```

### 3. JavaScript (no mesmo template, antes de `</body>`)

```javascript
function openModalWhatsApp(telefone, nome, vaga, data, hora) {
  document.getElementById('whatsapp-telefone').value = telefone;
  document.getElementById('modal-whatsapp').classList.remove('hidden');
  document.body.style.overflow = 'hidden';
}

function closeModalWhatsApp() {
  document.getElementById('modal-whatsapp').classList.add('hidden');
  document.body.style.overflow = '';
}

function enviarWhatsApp() {
  var tel = document.getElementById('whatsapp-telefone').value;
  var msg = document.getElementById('whatsapp-mensagem').value;
  if (msg.trim()) {
    window.open('https://wa.me/55' + tel + '?text=' + encodeURIComponent(msg), '_blank');
  }
  closeModalWhatsApp();
}
```

---

## Checklist

- [ ] **1.** Adicionar botão WhatsApp ao lado do telefone (linha 143)
- [ ] **2.** Criar modal de pré-visualização (padrão Style A existente)
- [ ] **3.** Implementar JS de abrir/fechar/enviar
- [ ] **4.** Passar dados do candidato via parâmetros JS
- [ ] **5.** Testar com dados reais (candidato com telefone + etapa agendada)
- [ ] **6.** Testar com dados parciais (candidato sem telefone ou sem etapa — botão não aparece)
- [ ] **7.** Verificar se `fa-brands fa-whatsapp` está disponível no Font Awesome

---

## Decisões Técnicas

| Decisão | Opção escolhida |
|---|---|
| Onde o botão aparece | `entrevistas/candidato.html` (tela de progresso) |
| Ação ao clicar | Abre modal (NÃO abre `wa.me` direto) |
| Mensagem | Renderizada por Jinja2 no textarea, editável pelo RH |
| Envio | JS lê textarea, `encodeURIComponent()`, `window.open('_blank')` |
| Limpeza do telefone | `replace` encadeado no template (ou JS) |
| Condição de exibição | `candidato.telefone` **E** `etapa_atual.agendado_para` |
| Novos arquivos Python | **Nenhum** |
| Novas rotas | **Nenhuma** |
| Migrations | **Nenhuma** |
