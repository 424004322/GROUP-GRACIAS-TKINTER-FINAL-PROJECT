import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
from database import (connect, money, status, totals, suggest_plan, substitutes, alt_name, add_flower, month_names, in_season, ROLES, GENERAL_GUIDE)

c = connect()
root = tk.Tk()
root.title('DangWise | Flower budget planner')
root.geometry('1100x740')
style = ttk.Style()
style.theme_use('clam')
style.configure('TButton', padding=6)
style.configure('Treeview', rowheight=26)

def fmt(n):
    return f'PHP {n / 100:,.2f}'

tk.Label(root, text='DangWise', font=('Arial', 26, 'bold'), fg='#245747').pack(anchor='w', padx=20, pady=(12, 0))
tk.Label(root, text='Offline flower market guide • Illustrative reference prices, not live Dangwa data').pack(anchor='w', padx=20)
nb = ttk.Notebook(root)
nb.pack(fill='both', expand=True, padx=20, pady=12)

def tab(name):
    f = ttk.Frame(nb, padding=12)
    nb.add(f, text=name)
    return f

home = tab('Home')
catalog = tab('Explore & catalog')
detail = tab('Details & substitutes')
builder = tab('Budget builder')
guide = tab('Care guide')
saved = tab('Saved lists & alerts')


def field(parent, label, row, values=None):
    ttk.Label(parent, text=label).grid(row=row, column=0, sticky='w', pady=4)
    v = tk.StringVar()
    w = ttk.Combobox(parent, textvariable=v, values=values, state='readonly') if values else ttk.Entry(parent, textvariable=v)
    w.grid(row=row, column=1, sticky='ew', padx=8)
    return v, w


def tree(parent, cols, height=7):
    box = ttk.Frame(parent)
    box.pack(fill='both', expand=True, pady=8)
    t = ttk.Treeview(box, columns=cols, show='headings', height=height)
    sb = ttk.Scrollbar(box, orient='vertical', command=t.yview)
    t.configure(yscrollcommand=sb.set)
    for x in cols:
        t.heading(x, text=x)
        t.column(x, width=115)
    t.tag_configure('Above baseline', foreground='#b3261e')
    t.tag_configure('Below baseline', foreground='#1b7a3d')
    t.tag_configure('Over budget', foreground='#b3261e')
    t.pack(side='left', fill='both', expand=True)
    sb.pack(side='right', fill='y')
    return t


def fill(t, rows, tag_col=-1):
    t.delete(*t.get_children())
    for r in rows:
        t.insert('', 'end', values=r, tags=(str(r[tag_col]),))


def selected(t):
    if not t.selection():
        raise ValueError('Select a record first.')
    return t.item(t.selection()[0], 'values')


def action(fn, changes_data=True):
    def run():
        try:
            fn()
            if changes_data:
                c.commit()
                refresh()
        except ValueError as e:
            c.rollback()
            messagebox.showwarning('Input error', str(e))
        except sqlite3.IntegrityError as e:
            c.rollback()
            msg = str(e)
            if 'FOREIGN KEY' in msg:
                msg = 'This flower is used in a saved list. Remove it from the list first.'
            elif 'UNIQUE' in msg:
                msg = 'That name already exists. Please use a different one.'
            messagebox.showwarning('Cannot save', msg)
        except sqlite3.Error as e:
            c.rollback()
            messagebox.showerror('Database error', str(e))
    return run


# ---------- Home ----------
summary = ttk.Label(home, font=('Arial', 17))
summary.pack(anchor='w', pady=(15, 2))
season_lbl = ttk.Label(home, font=('Arial', 12), wraplength=980)
season_lbl.pack(anchor='w', pady=(0, 10))
alerts = tree(home, ['Flower', 'Recorded price', 'In season now', 'Status'], height=12)

# ---------- Explore & catalog ----------
search = tk.StringVar()
role_filter = tk.StringVar()
role_filter.set('All')
filters = ttk.Frame(catalog)
filters.pack(fill='x')
ttk.Label(filters, text='Search flower name:').pack(side='left')
ttk.Entry(filters, textvariable=search).pack(side='left', fill='x', expand=True, padx=8)
ttk.Label(filters, text='Role:').pack(side='left')
ttk.Combobox(filters, textvariable=role_filter, values=['All'] + ROLES, state='readonly', width=10).pack(side='left', padx=8)
ct = tree(catalog, ['ID', 'Flower', 'Role', 'Colour', 'Price', 'Availability', 'Peak months', 'Status'], height=9)

upd = ttk.LabelFrame(catalog, text='Selected flower', padding=8)
upd.pack(fill='x')
price, _ = field(upd, 'Recorded price per stem', 0)
avail, _ = field(upd, 'Availability', 1, ['Available', 'Unavailable'])
avail.set('Available')


def update_price():
    i = int(selected(ct)[0])
    p = money(price.get())
    if p <= 0:
        raise ValueError('Price must be positive.')
    c.execute('UPDATE flowers SET current_price=?,availability=? WHERE id=?', (p, avail.get(), i))


def delete_flower():
    i = int(selected(ct)[0])
    if messagebox.askyesno('Confirm', 'Delete this flower from the catalog?'):
        c.execute('DELETE FROM flowers WHERE id=?', (i,))


def pick_flower(_=None):
    if ct.selection():
        r = c.execute('SELECT current_price,availability FROM flowers WHERE id=?', (int(selected(ct)[0]),)).fetchone()
        price.set(f'{r[0] / 100:.2f}')
        avail.set(r[1])


def open_add_dialog():
    d = tk.Toplevel(root)
    d.title('Add a new flower')
    d.transient(root)
    f = ttk.Frame(d, padding=12)
    f.pack(fill='both', expand=True)
    f.columnconfigure(1, weight=1)
    v_name, _ = field(f, 'Name', 0)
    v_role, _ = field(f, 'Role', 1, ROLES)
    v_color, _ = field(f, 'Colour', 2)
    v_low, _ = field(f, 'Baseline min (PHP)', 3)
    v_high, _ = field(f, 'Baseline max (PHP)', 4)
    v_price, _ = field(f, 'Recorded price (PHP)', 5)
    v_months, _ = field(f, 'Peak months (e.g. 1,2,12)', 6)
    v_desc, _ = field(f, 'Description (optional)', 7)
    v_care, _ = field(f, 'Care notes (optional)', 8)

    def save():
        add_flower(c, v_name.get(), v_role.get(), v_low.get(), v_high.get(), v_price.get(),
                   v_months.get(), v_color.get(), v_desc.get(), v_care.get())
        d.destroy()
        messagebox.showinfo('Saved', 'Flower added to the catalog.')

    ttk.Button(f, text='Save flower', command=action(save)).grid(row=9, column=1, sticky='e', pady=8)


ct.bind('<<TreeviewSelect>>', pick_flower)
ttk.Button(upd, text='Update price / availability', command=action(update_price)).grid(row=2, column=1, sticky='w', pady=4)
ttk.Button(upd, text='Delete flower', command=action(delete_flower)).grid(row=2, column=2, padx=8)
ttk.Button(upd, text='Add new flower…', command=open_add_dialog).grid(row=2, column=3, padx=8)

# ---------- Details & substitutes ----------
info = tk.Text(detail, height=16, wrap='word')
info.pack(fill='both', expand=True)


def show_detail():
    i = int(selected(ct)[0])
    name, role, low, high, p, avail_, peak, care_, desc, color, vase = c.execute(
        'SELECT common_name,role,baseline_min_price,baseline_max_price,current_price,availability,peak_months,care,description,color,vase_days FROM flowers WHERE id=?', (i,)).fetchone()
    state = status(p, low, high)
    lines = [f'{name}' + (f' ({color})' if color else ''),
             desc or 'No description yet.',
             '',
             f'Role: {role}',
             f'Baseline: {fmt(low)} – {fmt(high)}',
             f'Recorded: {fmt(p)} ({state}); {avail_}',
             f'Peak months: {month_names(peak)}' + ('  ← in season now' if in_season(peak) else ''),
             f'Vase life: about {vase} days' if vase else 'Vase life: not recorded',
             '',
             'CARE & FRESHNESS',
             care_ or 'No care notes yet.',
             '']
    if avail_ == 'Unavailable' or state == 'Above baseline':
        why = 'is unavailable' if avail_ == 'Unavailable' else 'is priced above its usual range'
        lines.append(f'ALTERNATIVES — {name} {why}, so consider:')
    else:
        lines.append('ALTERNATIVES (lookalikes first, then cheapest same-role flowers)')
    subs = substitutes(c, i)
    for n, sp, note, kind in subs:
        diff = p - sp
        cost = f'save {fmt(diff)}' if diff > 0 else f'costs {fmt(-diff)} more' if diff < 0 else 'same price'
        lines.append(f'• {n} [{kind}] {fmt(sp)}, {cost}\n    {note}')
    if not subs:
        lines.append('No other available flower to suggest.')
    info.delete('1.0', 'end')
    info.insert('end', '\n'.join(lines))
    nb.select(detail)


ttk.Button(upd, text='View details & alternatives', command=action(show_detail, False)).grid(row=2, column=0)
search.trace_add('write', lambda *_: refresh_catalog())
role_filter.trace_add('write', lambda *_: refresh_catalog())

# ---------- Budget builder ----------
bf = ttk.Frame(builder)
bf.pack(fill='x')
title, _ = field(bf, 'List title', 0)
occasion, _ = field(bf, 'Occasion', 1, ['Gift', 'Wedding', 'Memorial', 'Other'])
occasion.set('Gift')
budget, _ = field(bf, 'Budget (PHP)', 2)
plan_tree = tree(builder, ['Flower', 'Role', 'Qty', 'Unit price', 'Subtotal', 'Why picked', 'Alternative'], height=6)
plan_lbl = ttk.Label(builder, font=('Arial', 12))
plan_lbl.pack(anchor='w')


def create():
    if not title.get().strip():
        raise ValueError('Title required.')
    b = money(budget.get())
    if b <= 0:
        raise ValueError('Budget must be positive.')
    i = c.execute('INSERT INTO saved_shopping_lists(title,occasion,target_budget) VALUES(?,?,?)', (title.get().strip(), occasion.get(), b)).lastrowid
    plan = suggest_plan(c, b, occasion.get())
    for p in plan:
        c.execute('INSERT INTO bouquet_items(list_id,flower_id,quantity) VALUES(?,?,?)', (i, p['id'], p['qty']))
    fill(plan_tree, [(p['name'], p['role'], p['qty'], fmt(p['price']), fmt(p['qty'] * p['price']), p['reason'], alt_name(c, p['id']) or '—') for p in plan])
    spent = sum(p['qty'] * p['price'] for p in plan)
    if plan:
        plan_lbl.config(text=f'Suggested total: {fmt(spent)} of {fmt(b)} budget. Saved to “Saved lists & alerts”, where you can edit it.')
    else:
        plan_lbl.config(text='The budget is too low for any available flower. The empty list was saved; add items manually.')
    title.set('')
    budget.set('')


ttk.Button(bf, text='Generate and save list', command=action(create)).grid(row=3, column=1, sticky='w')
ttk.Label(builder, wraplength=980, text='How it works: the budget is split between focal flowers, fillers and greenery (the split depends on the occasion). '
          'For each role it picks the flower that is in season, fairly priced (not above baseline) and suits the occasion’s colors, then spends any leftover on extra stems. '
          'This is a simple heuristic, not an optimal bouquet design.').pack(anchor='w', pady=8)

# ---------- Care guide ----------
care_choice = tk.StringVar()
care_choice.set('General guide')
top = ttk.Frame(guide)
top.pack(fill='x', pady=(0, 8))
ttk.Label(top, text='Show:').pack(side='left')
care_box = ttk.Combobox(top, textvariable=care_choice, state='readonly', width=30)
care_box.pack(side='left', padx=8)
care = tk.Text(guide, wrap='word')
care.pack(fill='both', expand=True)


def show_care(_=None):
    pick = care_choice.get()
    if pick == 'General guide':
        text = GENERAL_GUIDE
    else:
        rows = c.execute('SELECT common_name,role,color,description,vase_days,care FROM flowers WHERE (?=\'All flowers\' OR common_name=?) ORDER BY common_name', (pick, pick)).fetchall()
        text = '\n\n'.join(f'{n} — {r}' + (f', {col}' if col else '') + f'\n{d or ""}\n' + (f'Vase life: about {v} days\n' if v else '') + (cr or '') for n, r, col, d, v, cr in rows)
    care.delete('1.0', 'end')
    care.insert('end', text)


care_box.bind('<<ComboboxSelected>>', show_care)

# ---------- Saved lists & alerts ----------
lt = tree(saved, ['ID', 'Title', 'Occasion', 'Budget', 'Estimate', 'Actual', 'Remaining', 'Budget check'], height=4)
it = tree(saved, ['Item ID', 'Flower', 'Quantity', 'Estimate', 'Actual cost', 'Price alert', 'Suggested alternative'], height=5)
sf = ttk.Frame(saved)
sf.pack(fill='x')
flower, fw = field(sf, 'Flower', 0, ['Select flower'])
qty, _ = field(sf, 'Quantity', 1)
actual, _ = field(sf, 'Actual total (blank = unpaid)', 2)
newbudget, _ = field(sf, 'New list budget', 3)


def list_id():
    return int(selected(lt)[0])


def load_items():
    try:
        i = list_id()
    except ValueError:
        return
    rows = c.execute('SELECT b.id,f.id,f.common_name,b.quantity,f.current_price,b.actual_cost,f.baseline_min_price,f.baseline_max_price,f.availability FROM bouquet_items b JOIN flowers f ON f.id=b.flower_id WHERE list_id=?', (i,)).fetchall()
    result = []
    for item_id, fid, n, q, p, cost, lo, hi, av in rows:
        state = status(p, lo, hi)
        # only suggest an alternative when it is needed: overpriced or unavailable
        alt = alt_name(c, fid) if state == 'Above baseline' or av == 'Unavailable' else ''
        result.append((item_id, n, q, fmt(q * p), '' if cost is None else fmt(cost), state, alt))
    fill(it, result, tag_col=5)
    newbudget.set(f'{c.execute("SELECT target_budget FROM saved_shopping_lists WHERE id=?", (i,)).fetchone()[0] / 100:.2f}')


def pick_item(_=None):
    """Selecting an item row pre-fills the edit fields."""
    if it.selection():
        r = c.execute('SELECT f.common_name,b.quantity,b.actual_cost FROM bouquet_items b JOIN flowers f ON f.id=b.flower_id WHERE b.id=?', (int(selected(it)[0]),)).fetchone()
        flower.set(r[0])
        qty.set(r[1])
        actual.set('' if r[2] is None else f'{r[2] / 100:.2f}')


lt.bind('<<TreeviewSelect>>', lambda e: load_items())
it.bind('<<TreeviewSelect>>', pick_item)


def save_item():
    i = list_id()
    try:
        q = int(qty.get())
    except ValueError:
        raise ValueError('Quantity must be a whole number.')
    if q <= 0 or q > 10000:
        raise ValueError('Quantity must be 1–10000.')
    r = c.execute('SELECT id FROM flowers WHERE common_name=?', (flower.get(),)).fetchone()
    if not r:
        raise ValueError('Select a flower.')
    a = None if not actual.get().strip() else money(actual.get())
    c.execute('INSERT INTO bouquet_items(list_id,flower_id,quantity,actual_cost) VALUES(?,?,?,?) ON CONFLICT(list_id,flower_id) DO UPDATE SET quantity=excluded.quantity,actual_cost=excluded.actual_cost', (i, r[0], q, a))


def delete_item():
    i = selected(it)[0]
    if messagebox.askyesno('Confirm', 'Delete item?'):
        c.execute('DELETE FROM bouquet_items WHERE id=?', (i,))


def delete_list():
    i = list_id()
    if messagebox.askyesno('Confirm', 'Delete list and its items?'):
        c.execute('DELETE FROM saved_shopping_lists WHERE id=?', (i,))


def change_budget():
    b = money(newbudget.get())
    if b <= 0:
        raise ValueError('Budget must be positive.')
    c.execute('UPDATE saved_shopping_lists SET target_budget=? WHERE id=?', (b, list_id()))


for j, (label, fn) in enumerate([('Add / update item', save_item), ('Delete item', delete_item), ('Delete list', delete_list), ('Update budget', change_budget)]):
    ttk.Button(sf, text=label, command=action(fn)).grid(row=j, column=2, padx=8)


# ---------- refreshing the screens ----------
def refresh_catalog():
    rows = c.execute('SELECT id,common_name,role,color,current_price,availability,peak_months,baseline_min_price,baseline_max_price FROM flowers WHERE common_name LIKE ? AND (?=\'All\' OR role=?) ORDER BY common_name',
                     ('%' + search.get() + '%', role_filter.get(), role_filter.get()))
    fill(ct, [(i, n, r, col or '', fmt(p), a, month_names(m), status(p, lo, hi)) for i, n, r, col, p, a, m, lo, hi in rows])


def refresh():
    refresh_catalog()
    keep = str(lt.item(lt.selection()[0], 'values')[0]) if lt.selection() else None  # remember chosen list
    lists = c.execute('SELECT id,title,occasion,target_budget FROM saved_shopping_lists').fetchall()
    result = []
    spent = 0
    for i, n, o, b in lists:
        est, act = totals(c, i)
        spent += act
        result.append((i, n, o, fmt(b), fmt(est), fmt(act), fmt(b - act), 'Over budget' if est > b else 'Within budget'))
    fill(lt, result)
    fill(it, [])
    for row in lt.get_children():  # re-select the same list so the user keeps their place
        if str(lt.item(row, 'values')[0]) == keep:
            lt.selection_set(row)
            break
    flowers = c.execute('SELECT common_name,current_price,baseline_min_price,baseline_max_price,peak_months FROM flowers ORDER BY common_name').fetchall()
    summary.config(text=f'{len(lists)} saved lists | Actual spending: {fmt(spent)}')
    seasonal = [n for n, p, lo, hi, m in flowers if in_season(m) and status(p, lo, hi) != 'Above baseline']
    season_lbl.config(text='Good buys now (in season and not above baseline): ' + (', '.join(seasonal) if seasonal else 'none right now'))
    fill(alerts, [(n, fmt(p), 'Yes' if in_season(m) else 'No', status(p, lo, hi)) for n, p, lo, hi, m in flowers])
    fw.config(values=[f[0] for f in flowers])
    options = ['General guide', 'All flowers'] + [f[0] for f in flowers]
    care_box.config(values=options)
    if care_choice.get() not in options:  # e.g. the flower was just deleted
        care_choice.set('General guide')
    show_care()


refresh()
root.protocol('WM_DELETE_WINDOW', lambda: (c.close(), root.destroy()))
root.mainloop()
