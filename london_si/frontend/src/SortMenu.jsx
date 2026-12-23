import { useEffect, useRef, useState } from 'react';

export default function SortMenu({ options, value, onChange }) {
  const [open, setOpen] = useState(false);
  const root = useRef(null);
  const items = () => [...root.current.querySelectorAll('[role=menuitemradio]')];
  const close = () => { setOpen(false); root.current.querySelector('.sort-button').focus(); };

  // when the list opens, put the keyboard on the current choice
  useEffect(() => { if (open) root.current.querySelector('[aria-checked=true]').focus(); }, [open]);

  const keys = (e) => {
    if (e.key === 'Escape' && open) return close();
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault();
    if (!open) return setOpen(true);
    const list = items();
    const step = e.key === 'ArrowDown' ? 1 : -1;
    list[(list.indexOf(document.activeElement) + step + list.length) % list.length].focus();
  };

  return (
    <div className="sort" ref={root} onKeyDown={keys}
      onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}>
      <button type="button" className="sort-button" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="muted">Sort</span> {options[value]} <span className="chevron" aria-hidden="true" />
      </button>
      {open && (
        <div className="sort-list" role="menu">
          {Object.entries(options).map(([key, label]) => (
            <button type="button" role="menuitemradio" aria-checked={key === value} key={key}
              onClick={() => { onChange(key); close(); }}>{label}</button>
          ))}
        </div>
      )}
    </div>
  );
}
