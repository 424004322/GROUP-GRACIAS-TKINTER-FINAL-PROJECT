"""DangWise data layer: database setup, validation and the business rules.

Nothing in this file imports Tkinter, so every function can be unit-tested
(see test_database.py) without opening a window.
"""
import sqlite3
from datetime import datetime
from pathlib import Path
from decimal import Decimal, InvalidOperation

DB = Path(__file__).with_name('dangwise.db')
SCHEMA_VERSION = 2
ROLES = ['Focal', 'Filler', 'Greenery']
MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
               'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
MONTH_ERROR = 'Peak months must be numbers from 1 to 12 separated by commas, e.g. 1,2,12.'
ALL_YEAR = ','.join(str(m) for m in range(1, 13))
MAX_STEMS = 12  # most stems of one flower the builder will suggest

# How the builder splits a budget between roles, and which colours suit each occasion.
OCCASIONS = {
    'Gift':     {'split': {'Focal': .55, 'Filler': .30, 'Greenery': .15}, 'colors': []},
    'Wedding':  {'split': {'Focal': .60, 'Filler': .25, 'Greenery': .15}, 'colors': ['white', 'pink', 'cream']},
    'Memorial': {'split': {'Focal': .40, 'Filler': .45, 'Greenery': .15}, 'colors': ['white', 'cream', 'yellow']},
    'Other':    {'split': {'Focal': .55, 'Filler': .30, 'Greenery': .15}, 'colors': []},
}

# ---------- starter catalog ----------
# (name, role, baseline min, baseline max, recorded price, peak months, colour, vase-life days, description, care)
# Prices are in centavos per stem and are ILLUSTRATIVE, not live Dangwa data.
CATALOG = [
    ('Rose', 'Focal', 4000, 7000, 8000, '2,12', 'Red', 7,
     'Classic romantic bloom with layered petals; the Valentine’s and anniversary favorite, sold in many colors.',
     'Pick fresh: firm, tight-to-just-opening buds with green sepals and no browning on outer petals.\n'
     'Avoid: drooping heads, bruised or see-through petals, slimy stem ends.\n'
     'Home care: strip leaves below the water line, re-cut 2 cm at an angle, use a clean vase with flower food, change water every 1–2 days.'),
    ('Carnation', 'Focal', 2000, 4000, 3000, '1,2', 'Pink', 14,
     'Ruffled, long-lasting bloom that is budget friendly and comes in many colors; a good rose alternative.',
     'Pick fresh: firm ruffled blooms, tight green calyx, straight stems with crisp nodes.\n'
     'Avoid: papery or browning petal edges, soft stems at the nodes.\n'
     'Home care: cut just above a node at an angle, remove leaves below water, keep away from ripening fruit (it makes them age faster).'),
    ('Chrysanthemum', 'Filler', 1500, 3500, 2500, '10,11', 'White', 14,
     'Round, full blooms (pompon or spray types); the Undas and memorial staple and very durable.',
     'Pick fresh: crisp green leaves; for spray types a few buds still closed.\n'
     'Avoid: yellowing or spotted leaves, petals that shatter when touched.\n'
     'Home care: strip lower leaves, re-cut the woody stem end, use a clean vase and change water every 2 days.'),
    ('Baby’s breath', 'Filler', 1000, 3000, 2000, '1,12', 'White', 7,
     'Cloud of tiny white blooms that fills gaps between larger flowers; also dries well.',
     'Pick fresh: sprays that look full, most florets open with some buds left.\n'
     'Avoid: browning or dropping florets, a musty smell.\n'
     'Home care: re-cut stems, use clean water with flower food, keep out of direct sun; hang upside down to dry as a keepsake.'),
    ('Sunflower', 'Focal', 3500, 7000, 5000, '3,4,5', 'Yellow', 7,
     'Big, cheerful golden bloom with a dark center; a bold, affordable focal flower.',
     'Pick fresh: bright petals, face held upright, thick green stem, no dark spots on leaves.\n'
     'Avoid: drooping heads, curling petals, a brown or dry center.\n'
     'Home care: they drink a lot, so use plenty of water and top up daily; remove lower leaves and re-cut stems.'),
    ('Gerbera', 'Focal', 2500, 4500, 3500, '11,12,1,2', 'Orange', 7,
     'Bright daisy-type flower with a single bloom per stem; cheerful and good value.',
     'Pick fresh: flat open petals, tight clean center, straight firm stems.\n'
     'Avoid: curled or see-through petals, soft or bent stem necks.\n'
     'Home care: use shallow water (about 5–8 cm) in a very clean vase, change it daily, and re-cut under water if the neck bends.'),
    ('Stargazer Lily', 'Focal', 6000, 12000, 9000, '2,5,11', 'Pink', 10,
     'Large, fragrant, star-shaped blooms; very showy so a few stems go a long way.',
     'Pick fresh: several buds that show color but are still closed, with green leaves.\n'
     'Avoid: stems already fully open (shorter vase life) and yellowing leaves.\n'
     'Home care: remove the orange pollen anthers as blooms open to prevent stains and prolong the flower; toxic to cats, so keep out of reach.'),
    ('Tulip', 'Focal', 8000, 15000, 12000, '2,3', 'Pink', 5,
     'Imported cup-shaped spring flower with a clean, elegant look; pricey and sensitive to heat.',
     'Pick fresh: closed buds showing color, firm stems, green leaves.\n'
     'Avoid: wide-open blooms with loose petals, drooping stems.\n'
     'Home care: keep in cool water and a cool room; stems keep growing and bend toward light, so rotate the vase. Expect a short life in hot weather.'),
    ('Dendrobium Orchid', 'Focal', 3000, 7000, 4500, '6,7,8,9', 'Purple', 14,
     'Arching sprays of small orchid blooms; elegant and long lasting for the price.',
     'Pick fresh: flowers open at the bottom with buds near the tip; waxy, firm petals.\n'
     'Avoid: see-through, spotted or shriveled petals.\n'
     'Home care: re-cut stems, remove faded blooms, keep away from drafts and ripening fruit.'),
    ('Anthurium', 'Focal', 5000, 10000, 7000, '5,6,7,8', 'Red', 21,
     'Glossy heart-shaped tropical bloom; modern look and one of the longest-lasting cut flowers.',
     'Pick fresh: glossy, firm heart-shaped spathe and a firm center spike.\n'
     'Avoid: brown edges, dull or wrinkled spathe.\n'
     'Home care: re-cut stems, change water weekly; avoid chilly air-conditioning blasts, since tropical flowers dislike cold.'),
    ('Lisianthus', 'Filler', 4000, 8000, 5500, '11,12,1,2', 'White', 10,
     'Soft, ruffled, rose-like blooms in pastels; a refined secondary flower.',
     'Pick fresh: several buds on each stem with a few blooms open; soft petals without browning.\n'
     'Avoid: fully open papery flowers, bent stems.\n'
     'Home care: use a clean vase with flower food and remove faded blooms so the buds can open.'),
    ('Gladiolus', 'Focal', 2500, 5000, 3500, '10,11', 'White', 7,
     'Tall spike with many trumpet-shaped florets; adds height and drama to large arrangements.',
     'Pick fresh: bottom 2–3 florets open and the rest in bud, with a tall straight stem.\n'
     'Avoid: every floret already open, brown tips.\n'
     'Home care: re-cut stems, remove faded lower florets, and keep upright because the tips curve upward if laid flat.'),
    ('Statice', 'Filler', 1500, 3500, 2000, '12,1,2', 'Purple', 21,
     'Papery clusters of tiny blooms in vivid colors; a long-lasting filler that dries well.',
     'Pick fresh: bright, papery clusters on firm stems.\n'
     'Avoid: browning clusters, soft stems.\n'
     'Home care: needs little water and lasts a long time; hang upside down to dry for a keepsake.'),
    ('Eucalyptus', 'Greenery', 2000, 4500, 3000, ALL_YEAR, 'Green', 10,
     'Silver-green aromatic foliage that adds shape and a fresh scent to a bouquet.',
     'Pick fresh: supple silver-green leaves with a strong scent.\n'
     'Avoid: dry, brittle leaves or stems that are dropping leaves.\n'
     'Home care: split or crush the bottom 2–3 cm of the woody stem, give plenty of water, change it every 2 days; it also dries well.'),
    ('Leatherleaf fern', 'Greenery', 500, 1500, 800, ALL_YEAR, 'Green', 14,
     'Glossy deep-green fern fronds used as a backing for bouquets; cheap and very durable.',
     'Pick fresh: glossy dark green fronds without yellow or brown edges.\n'
     'Avoid: curling, browning fronds.\n'
     'Home care: soak in cool water for about an hour before arranging; lasts a long time.'),
]

# (flower, alternative, why it looks similar) -- stored in both directions
LINKS = [
    ('Rose', 'Carnation', 'Ruffled, layered petals in the same colors; sturdier and usually cheaper.'),
    ('Rose', 'Lisianthus', 'Soft, open, rose-like blooms in similar pastel shades.'),
    ('Sunflower', 'Gerbera', 'Large daisy face in warm yellow and orange tones.'),
    ('Sunflower', 'Chrysanthemum', 'Round golden-yellow blooms; a cheaper way to get the sunny look.'),
    ('Stargazer Lily', 'Gladiolus', 'Tall stems with several large trumpet-shaped blooms.'),
    ('Stargazer Lily', 'Dendrobium Orchid', 'Elegant star-shaped blooms for a dressy look.'),
    ('Tulip', 'Lisianthus', 'Cup-shaped, smooth pastel blooms.'),
    ('Tulip', 'Gerbera', 'Clean, bright, simple single-stem blooms.'),
    ('Dendrobium Orchid', 'Anthurium', 'Exotic tropical look with a long vase life.'),
    ('Baby’s breath', 'Statice', 'Clouds of tiny blooms; statice lasts longer and dries well.'),
    ('Baby’s breath', 'Chrysanthemum', 'Small white blooms (spray types) that fill gaps the same way.'),
    ('Eucalyptus', 'Leatherleaf fern', 'Green backing foliage that frames the flowers.'),
]

GENERAL_GUIDE = '''HOW TO SPOT FRESH FLOWERS
• Petals: fresh = firm, vivid, buds tight or just opening. Old = limp, see-through or browning edges, petals dropping.
• Stems: fresh = firm and green with a clean, pale cut end. Old = slimy, dark or mushy with a sour smell.
• Leaves: fresh = crisp and green. Old = yellowing, spotted or moldy.
• Buckets: clean water is a good sign. Cloudy, smelly water means bacteria that shorten vase life.
• Cold-storage stock: flowers that are already fully open will not last long. Ask when they arrived and look at the cut ends.
• Price check: if the price is far above the usual range and the flowers look tired, walk away or ask for a substitute.

REVIVING WILTED STEMS
• Re-cut 1–2 cm off the stem at an angle with a sharp knife, ideally under water.
• Stand in clean lukewarm water for 1–2 hours in a cool place.
• Drooping rose heads: re-cut under water, then loosely wrap the bunch in paper and let it drink for an hour or two.
• Woody stems (eucalyptus, some mums): split or crush the bottom 2–3 cm so they can take up water.

MAKING FLOWERS LAST IN WARM WEATHER
• Buy early in the morning and keep the bunch in shade or wrapped in damp paper while traveling.
• Keep vases out of direct sun, away from fans and ripening fruit.
• Use a clean vase, change the water every 1–2 days, and add flower food.
• Move arrangements to the coolest room at night (air-conditioning is fine, but not in front of a vent).
• Remove faded blooms and any leaves below the water line.'''


# ---------- validation helpers ----------
def money(value):
    """Turn text like '12.34' into integer centavos (1234). Raises ValueError if invalid."""
    try:
        n = Decimal(str(value))
        if not n.is_finite() or n < 0 or n > 1000000 or n != n.quantize(Decimal('.01')):
            raise ValueError()
        return int(n * 100)
    except (InvalidOperation, ValueError):
        raise ValueError('Enter an amount from 0 to 1,000,000 with at most two decimal places.')


def parse_months(text):
    """'12, 2,2' -> '2,12'. Keeps the stored format clean and sorted."""
    try:
        nums = sorted({int(x) for x in text.split(',')})
    except ValueError:
        raise ValueError(MONTH_ERROR)
    if not nums or nums[0] < 1 or nums[-1] > 12:
        raise ValueError(MONTH_ERROR)
    return ','.join(str(n) for n in nums)


def month_names(peak):
    """'2,12' -> 'Feb, Dec'; all twelve months -> 'Year-round'."""
    months = peak.split(',')
    if len(months) == 12:
        return 'Year-round'
    return ', '.join(MONTH_NAMES[int(m) - 1] for m in months)


def in_season(peak, month=None):
    """True if the given month (default: this month) is one of the peak months."""
    month = month or datetime.now().month
    return str(month) in peak.split(',')


# ---------- database setup ----------
def connect(path=DB):
    """Open the database, create/upgrade the tables, and load the starter catalog once."""
    c = sqlite3.connect(path)
    c.execute('PRAGMA foreign_keys=ON')
    c.executescript('''CREATE TABLE IF NOT EXISTS flowers(id INTEGER PRIMARY KEY, common_name TEXT UNIQUE NOT NULL, role TEXT, baseline_min_price INTEGER, baseline_max_price INTEGER, current_price INTEGER, availability TEXT, peak_months TEXT, care TEXT, description TEXT, color TEXT, vase_days INTEGER);
    CREATE TABLE IF NOT EXISTS saved_shopping_lists(id INTEGER PRIMARY KEY, title TEXT UNIQUE, occasion TEXT, target_budget INTEGER);
    CREATE TABLE IF NOT EXISTS bouquet_items(id INTEGER PRIMARY KEY, list_id INTEGER REFERENCES saved_shopping_lists(id) ON DELETE CASCADE, flower_id INTEGER REFERENCES flowers(id), quantity INTEGER CHECK(quantity>0), actual_cost INTEGER, UNIQUE(list_id,flower_id));
    CREATE TABLE IF NOT EXISTS flower_substitutes(id INTEGER PRIMARY KEY, primary_flower_id INTEGER REFERENCES flowers(id) ON DELETE CASCADE, substitute_flower_id INTEGER REFERENCES flowers(id) ON DELETE CASCADE, similarity_note TEXT, UNIQUE(primary_flower_id,substitute_flower_id));''')
    upgrade(c)
    c.commit()
    return c


def upgrade(c):
    """Bring an older dangwise.db up to date WITHOUT touching the user's prices or lists."""
    have = {r[1] for r in c.execute('PRAGMA table_info(flowers)')}
    for col, kind in [('description', 'TEXT'), ('color', 'TEXT'), ('vase_days', 'INTEGER')]:
        if col not in have:
            c.execute(f'ALTER TABLE flowers ADD COLUMN {col} {kind}')
    if c.execute('PRAGMA user_version').fetchone()[0] < SCHEMA_VERSION:
        seed_catalog(c)  # runs once only, so flowers the user deletes later do not come back
        c.execute(f'PRAGMA user_version={SCHEMA_VERSION}')


def seed_catalog(c):
    for name, role, low, high, price, months, color, vase, desc, care in CATALOG:
        row = c.execute('SELECT id,description FROM flowers WHERE common_name=?', (name,)).fetchone()
        if row is None:
            c.execute('INSERT INTO flowers(common_name,role,baseline_min_price,baseline_max_price,current_price,availability,peak_months,color,vase_days,description,care) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                      (name, role, low, high, price, 'Available', months, color, vase, desc, care))
        elif row[1] is None:  # an older flower: add the new info but keep its price and baseline
            c.execute('UPDATE flowers SET color=?,vase_days=?,description=?,care=? WHERE id=?', (color, vase, desc, care, row[0]))
    for a, b, note in LINKS:
        ids = [c.execute('SELECT id FROM flowers WHERE common_name=?', (n,)).fetchone() for n in (a, b)]
        if all(ids):
            for x, y in ((ids[0][0], ids[1][0]), (ids[1][0], ids[0][0])):
                c.execute('INSERT OR IGNORE INTO flower_substitutes(primary_flower_id,substitute_flower_id,similarity_note) VALUES(?,?,?)', (x, y, note))


def add_flower(c, name, role, low, high, price, months, color='', description='', care=''):
    """Validate and insert a new flower. Raises ValueError with a readable message."""
    name = name.strip()
    if not name:
        raise ValueError('Flower name is required.')
    if c.execute('SELECT 1 FROM flowers WHERE lower(common_name)=lower(?)', (name,)).fetchone():
        raise ValueError(f'"{name}" is already in the catalog.')
    if role not in ROLES:
        raise ValueError('Select a role (Focal, Filler or Greenery).')
    low, high, price = money(low), money(high), money(price)
    if low <= 0 or high < low:
        raise ValueError('Baseline minimum must be positive and not higher than the maximum.')
    if price <= 0:
        raise ValueError('Recorded price must be positive.')
    c.execute('INSERT INTO flowers(common_name,role,baseline_min_price,baseline_max_price,current_price,availability,peak_months,color,description,care) VALUES(?,?,?,?,?,?,?,?,?,?)',
              (name, role, low, high, price, 'Available', parse_months(months), color.strip(),
               description.strip() or 'No description yet.', care.strip() or 'No care notes yet.'))


# ---------- business rules ----------
def status(price, low, high):
    """Compare a recorded price with the flower's baseline range."""
    return 'Above baseline' if price > high else 'Below baseline' if price < low else 'Within baseline'


def totals(c, list_id):
    """Return (estimated total, actual total) in centavos for one saved list."""
    rows = c.execute('SELECT b.quantity,f.current_price,b.actual_cost FROM bouquet_items b JOIN flowers f ON f.id=b.flower_id WHERE list_id=?', (list_id,)).fetchall()
    return sum(q * p for q, p, a in rows), sum(a for q, p, a in rows if a is not None)


def substitutes(c, flower_id):
    """Alternatives for a flower: (name, price, note, kind).
    'Matched look' = curated lookalikes first; 'Same role' = any other available flower
    that plays the same part in a bouquet. Unavailable flowers are never suggested."""
    curated = c.execute("SELECT f.common_name,f.current_price,s.similarity_note FROM flower_substitutes s JOIN flowers f ON f.id=s.substitute_flower_id WHERE s.primary_flower_id=? AND f.availability='Available' ORDER BY f.current_price", (flower_id,)).fetchall()
    result = [(n, p, note, 'Matched look') for n, p, note in curated]
    taken = {n for n, p, note in curated}
    role = c.execute('SELECT role FROM flowers WHERE id=?', (flower_id,)).fetchone()[0]
    for n, p in c.execute("SELECT common_name,current_price FROM flowers WHERE role=? AND id!=? AND availability='Available' ORDER BY current_price", (role, flower_id)):
        if n not in taken:
            result.append((n, p, 'Fills the same role in a bouquet; look not verified.', 'Same role'))
    return result


def alt_name(c, flower_id):
    """Name of the best alternative: the first one (lookalikes first) that is not priced above its baseline."""
    for name, price, note, kind in substitutes(c, flower_id):
        low, high = c.execute('SELECT baseline_min_price,baseline_max_price FROM flowers WHERE common_name=?', (name,)).fetchone()
        if status(price, low, high) != 'Above baseline':
            return name
    return ''


def score_flower(price, low, high, peak, color, wanted_colors, month=None):
    """Score a flower for the builder. Higher is better. Returns (score, reasons)."""
    score, why = 0, []
    if in_season(peak, month):
        score += 2
        why.append('in season')
    state = status(price, low, high)
    if state == 'Below baseline':
        score += 2
        why.append('below usual price')
    elif state == 'Within baseline':
        score += 1
        why.append('fair price')
    else:
        score -= 2  # paying a "panic premium"
    if (color or '').lower() in wanted_colors:
        score += 1
        why.append(f'{color.lower()} suits this occasion')
    return score, why


def suggest_plan(c, budget, occasion, month=None):
    """Build a bouquet plan as a list of dicts (id, name, role, qty, price, reason).

    1. Split the budget between Focal / Filler / Greenery (percentages depend on the occasion).
    2. For each role pick the best-scoring available flower (see score_flower).
    3. Buy as many stems as that role's share allows, at most MAX_STEMS.
    4. Spend any money left over on extra stems, focal flowers first.
    The total never goes over the budget."""
    cfg = OCCASIONS.get(occasion, OCCASIONS['Other'])
    rows = c.execute("SELECT id,common_name,role,current_price,baseline_min_price,baseline_max_price,peak_months,color FROM flowers WHERE availability='Available' AND current_price>0").fetchall()
    plan, left = [], budget
    for role, share in cfg['split'].items():
        allowance = min(left, int(budget * share))
        options = []
        for fid, name, r, price, low, high, peak, color in rows:
            if r == role and price <= left:
                score, why = score_flower(price, low, high, peak, color, cfg['colors'], month)
                options.append((score, price, fid, name, why))
        affordable = [o for o in options if o[1] <= allowance] or options  # prefer flowers that fit the role's share
        if not affordable:
            continue
        score, price, fid, name, why = max(affordable, key=lambda o: (o[0], -o[1], -o[2]))
        qty = min(MAX_STEMS, max(1, allowance // price), left // price)
        left -= qty * price
        plan.append({'id': fid, 'name': name, 'role': role, 'qty': qty, 'price': price,
                     'reason': ', '.join(why) or 'best available for this role'})
    for p in plan:  # leftover money -> extra stems
        extra = min(MAX_STEMS - p['qty'], left // p['price'])
        p['qty'] += extra
        left -= extra * p['price']
    return plan


def suggest(c, budget, occasion, month=None):
    """Same plan as suggest_plan, reduced to (flower_id, quantity) pairs for saving."""
    return [(p['id'], p['qty']) for p in suggest_plan(c, budget, occasion, month)]
