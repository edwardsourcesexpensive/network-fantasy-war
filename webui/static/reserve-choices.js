/* Private, server-authoritative card choices shared by both game UIs. */
(() => {
  const style = document.createElement('style');
  style.textContent = `
    #card-choice-overlay[hidden]{display:none}
    #card-choice-overlay{position:fixed;inset:0;z-index:175;display:flex;align-items:center;justify-content:center;padding:14px;background:#08090de8;color:#eee3d1}
    #card-choice-dialog{width:min(760px,100%);max-height:calc(100dvh - 28px);overflow:auto;box-sizing:border-box;padding:18px;border:1px solid #c5a66c;background:radial-gradient(ellipse at top,#433445,#1a181c 65%);box-shadow:0 18px 45px #000c}
    #card-choice-dialog h2{margin:0 0 8px;color:#ebd29f;font:20px Georgia,serif}
    #card-choice-dialog p{margin:6px 0 12px;font:14px/1.4 Georgia,serif}
    #card-choice-options{display:flex;justify-content:safe center;gap:10px;overflow-x:auto;padding:4px 0}
    .card-choice-item{flex:0 0 min(180px,60vw);padding:5px;background:#29232a;border:1px solid #a38657;color:#f4e6ce;cursor:pointer;font:14px/1.35 Georgia,serif}
    .card-choice-item[aria-pressed=true]{outline:3px solid #e4c878}
    .card-choice-item:disabled{opacity:.45;cursor:not-allowed}
    .card-choice-item img{display:block;width:100%;max-height:32vh;aspect-ratio:2/3;object-fit:contain}
    .card-choice-item span{display:block;padding:5px 2px}
    .card-choice-item small{display:block;text-align:left;font:12px/1.35 sans-serif}
    .card-choice-reserve,#card-choice-confirm,#card-choice-position{min-height:44px;padding:8px 14px;background:#493925;border:1px solid #d1b37a;color:#fff3d6;font:15px Georgia,serif}
    .card-choice-reserve{flex:1;min-width:125px;cursor:pointer}
    #card-choice-position{width:100%;margin:10px 0}
    #card-choice-confirm:disabled{opacity:.45}
    @media(max-width:520px){#card-choice-dialog{padding:12px}.card-choice-item{flex-basis:min(150px,58vw)}}
  `;
  document.head.appendChild(style);
  const overlay = document.createElement('div');
  overlay.id = 'card-choice-overlay';
  overlay.hidden = true;
  overlay.setAttribute('role', 'dialog');
  overlay.setAttribute('aria-modal', 'true');
  overlay.setAttribute('aria-labelledby', 'card-choice-title');
  const dialog = document.createElement('section');
  dialog.id = 'card-choice-dialog';
  overlay.appendChild(dialog);
  document.body.appendChild(overlay);
  let renderedKey = null;
  let previousFocus = null;

  window.renderCardChoice = (state, viewer, send, canShow = true) => {
    const choice = state && state.pending_card_choice;
    if (!choice || !canShow) {
      const wasOpen = !overlay.hidden;
      overlay.hidden = true;
      renderedKey = null;
      dialog.replaceChildren();
      if (!choice && canShow && wasOpen && previousFocus?.isConnected) previousFocus.focus({preventScroll:true});
      return;
    }
    const key = choice.id + ':' + choice.stage;
    if (!overlay.hidden && key === renderedKey) return;
    if (overlay.hidden) previousFocus = document.activeElement;
    renderedKey = key;
    dialog.replaceChildren();
    const title = document.createElement('h2');
    title.id = 'card-choice-title';
    title.textContent = choice.source;
    const instruction = document.createElement('p');
    const options = document.createElement('div');
    options.id = 'card-choice-options';
    dialog.append(title, instruction, options);
    if (choice.stage === 'choose_reserve') {
      instruction.textContent = 'Elige la reserva que deseas mirar:';
      [viewer, 1 - viewer].forEach(player => {
        const button = document.createElement('button');
        button.type = 'button'; button.className = 'card-choice-reserve';
        button.dataset.reservePlayer = player;
        button.textContent = player === viewer ? 'Tu reserva' : 'Reserva rival';
        button.addEventListener('click', () => send({id: choice.id, reserve_player: player}));
        options.appendChild(button);
      });
    } else if (choice.stage === 'choose_bottom' || choice.stage === 'choose_free_play') {
      instruction.textContent = (choice.stage === 'choose_bottom'
        ? 'Elige una carta para colocarla al fondo de la reserva.'
        : 'Elige una carta y una posición válida para jugarla sin gastar otra acción.')
        + (choice.cards.length > 2 ? ' Desliza las cartas para verlas todas.' : '');
      const select = document.createElement('select');
      select.id = 'card-choice-position'; select.setAttribute('aria-label', 'Posición para jugar la carta');
      select.hidden = true;
      const confirm = document.createElement('button');
      confirm.type = 'button'; confirm.id = 'card-choice-confirm'; confirm.textContent = 'Jugar carta';
      confirm.hidden = true; confirm.disabled = true;
      let selectedIndex = null;
      choice.cards.forEach((card, index) => {
        const button = document.createElement('button');
        button.type = 'button'; button.className = 'card-choice-item'; button.dataset.choiceCard = index;
        const img = document.createElement('img'); img.src = '/api/card-svg/' + encodeURIComponent(card.name); img.alt = '';
        const name = document.createElement('span'); name.textContent = card.name;
        button.append(img, name);
        (card.abilities || []).forEach(text => { const info = document.createElement('small'); info.textContent = text; button.appendChild(info); });
        if (choice.stage === 'choose_free_play' && !(card.positions || []).length) {
          button.disabled = true;
          const warning = document.createElement('small'); warning.textContent = 'Sin posición válida'; button.appendChild(warning);
        }
        button.addEventListener('click', () => {
          if (choice.stage === 'choose_bottom') {
            send({id: choice.id, card_index: index});
            return;
          }
          selectedIndex = index;
          options.querySelectorAll('.card-choice-item').forEach(el => el.setAttribute('aria-pressed', String(el === button)));
          select.replaceChildren();
          card.positions.forEach(pos => {
            const option = document.createElement('option');
            option.value = JSON.stringify(pos);
            option.textContent = pos.layer === 0 ? 'Frontera' : 'Capa ' + pos.layer + ' · Meridiano ' + pos.meridian;
            select.appendChild(option);
          });
          select.hidden = false; confirm.hidden = false; confirm.disabled = false;
          select.focus({preventScroll:true});
        });
        options.appendChild(button);
      });
      confirm.addEventListener('click', () => {
        if (selectedIndex === null || !select.value) return;
        send({id: choice.id, card_index: selectedIndex, ...JSON.parse(select.value)});
      });
      dialog.append(select, confirm);
    } else {
      instruction.textContent = 'Esperando una opción válida.';
    }
    overlay.hidden = false;
    const first = options.querySelector('button:not(:disabled)');
    if (first) first.focus({preventScroll:true});
  };
  document.addEventListener('keydown', event => {
    if (overlay.hidden || event.key !== 'Tab') return;
    const controls = [...dialog.querySelectorAll('button:not(:disabled), select:not([hidden]):not(:disabled)')];
    if (!controls.length) return;
    const first = controls[0], last = controls[controls.length - 1];
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
  });
})();
