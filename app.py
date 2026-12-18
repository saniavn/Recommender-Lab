import json
import os
import random
from flask import Flask, render_template, request, redirect, url_for, jsonify
from collections import Counter, defaultdict
import math
app = Flask(__name__)

# File and directory paths
BASE = os.path.dirname(__file__)
DATA = os.path.join(BASE, 'videos.json')
USERS_DIR = os.path.join(BASE, 'users')
os.makedirs(USERS_DIR, exist_ok=True)
DEMO_USERS_DIR = os.path.join(BASE, 'demo_users')

# Load video metadata
with open(DATA, 'r', encoding='utf-8') as f:
    VIDEOS = json.load(f)
CHARACTERS = [
    # 'profile'  = what they like (drives the green regions and the match %)
    # 'dislikes' = one topic each dislikes, so every map also has a red region
    #              and students can see that neighbours are not all-positive.
    {"id": "ava", "name": "Ava", "emoji": "👩🏽", "profile": {"nature": 10, "ocean": 8, "plant": 7, "water": 5}, "dislikes": ["sport"]},
    {"id": "leo", "name": "Leo", "emoji": "👦🏼", "profile": {"animal": 10, "funny": 9, "unreal": 7, "cat": 5}, "dislikes": ["sport"]},
    {"id": "mia", "name": "Mia", "emoji": "👧🏻", "profile": {"art": 10, "painting": 8, "colorful": 6, "drawing": 5}, "dislikes": ["volcano"]},
    {"id": "sam", "name": "Sam", "emoji": "🧒🏾", "profile": {"space": 10, "science": 8, "astronaut": 6, "universe": 5}, "dislikes": ["food"]},
    {"id": "zoe", "name": "Zoe", "emoji": "👩🏼‍🦰", "profile": {"volcano": 10, "earth": 8, "mountain": 7, "nature": 4}, "dislikes": ["ocean"]},
]

def compute_characters(likes_tags):
    def dot(a, b): return sum(a.get(k, 0) * b.get(k, 0) for k in set(a) | set(b))
    def mag(v):    return math.sqrt(sum(x * x for x in v.values()))
    user_vec = dict(likes_tags)
    mu = mag(user_vec)
    out = []
    for char in CHARACTERS:
        mc = mag(char['profile'])
        match = 0 if (mu == 0 or mc == 0) else int(dot(user_vec, char['profile']) / (mu * mc) * 100)
        out.append({"id": char["id"], "name": char["name"], "emoji": char["emoji"], "match": match})
    out.sort(key=lambda x: x["match"], reverse=True)
    return out
TAG_FAMILIES = {
    'cat': ['cat', 'kitten'],
    'dog': ['dog', 'puppy'],
    'bird': ['bird', 'birds', 'eagle', 'macaw', 'parrot', 'peacock', 'seagull', 'cockatoo', 'flamingo', 'roadrunner', 'ostrich'],
    'space': ['space', 'universe', 'galaxy', 'astronaut', 'moon', 'earth', 'mars', 'planet', 'asteroid', 'orbit', 'nebula', 'stars', 'astronomy', 'spaceship', 'satellite'],
    'ocean': ['ocean', 'sea', 'beach', 'water', 'underwater', 'coastal', 'wave', 'coral', 'lake', 'river', 'ships', 'boat'],
    'mountain': ['mountain', 'mountains', 'cliffs', 'snow', 'volcano', 'eruption', 'magma', 'lava'],
    'plant': ['plant', 'plants', 'flower', 'flowers', 'tulips', 'tree', 'garden', 'gardening', 'soil', 'seed', 'growing', 'tomatoes', 'branches'],
    'art': ['art', 'painting', 'palette', 'colors', 'brush', 'watercolor', 'canvas', 'pottery', 'clay', 'crafting', 'drawing', 'sketch', 'marker', 'abstract'],
    'science': ['science', 'lab', 'scientist', 'microscope', 'research', 'biology'],
    'vehicle': ['car', 'driving', 'vehicle', 'bicycle', 'highway', 'road', 'limo'],
    'unreal/funny': ['unreal', 'funny', 'meme', 'cartoon', 'dancing', 'wigs', 'dinosaur', 'mermaid', 'bigfoot']
}

def get_parent_tag(raw_tag):
    for parent, family in TAG_FAMILIES.items():
        if raw_tag in family:
            return parent
    return raw_tag


# ── Teacher materials for each lesson (shown by the "Lesson materials"
# button on the Table of Contents page). Paste a link (Google Docs/Slides,
# or a file in static/, e.g. '/static/materials/lesson1_plan.pdf') to switch
# that item from "Coming soon" to an Open button.
LESSON_MATERIALS = {
    # Lesson Plan, Student Worksheet and Rubric open inside the app
    # (/lesson_materials/<n>, files in templates/materials/). Slides: a link,
    # or a PDF in static/.
    1: {'slides': '/static/lesson1_slides.pdf'},
    2: {'slides': '/static/lesson2_slides.pdf'},
    3: {'slides': '/static/lesson3_slides.pdf'},
}

def mary_interest_families(history=None):
    """Topics Mary already likes: her Lesson 1 profile (cats, space,
    funny...), plus any topic she has now liked at least TOPIC_MIN_LIKES (3)
    videos of. One or two ocean likes are not an interest yet, so
    Collaborative keeps offering ocean until the third one."""
    fams = set()
    for mid in MARY_LIKE_IDS:
        v = next((x for x in VIDEOS if str(x['id']) == str(mid)), None)
        if v:
            fams |= {get_parent_tag(t) for t in v.get('tags', [])}
    fams &= set(TAG_FAMILIES)
    counts = Counter()
    for vid_id in (history or []):
        if str(vid_id) in MARY_LIKE_IDS:
            continue
        v = next((x for x in VIDEOS if str(x['id']) == str(vid_id)), None)
        if v:
            for t in {get_parent_tag(x) for x in v.get('tags', [])} - GENERIC_TOPICS:
                counts[t] += 1
    fams |= {t for t, n in counts.items() if n >= TOPIC_MIN_LIKES}
    return fams


# A person "likes" a topic only once they have liked at least this many
# videos of it: one liked video does not show an interest.
TOPIC_MIN_LIKES = 3
# The similar people Lesson 3 shows (Collaborative Filtering pages).
LESSON3_NEIGHBORS = ['leo', 'ava']
# Tags too broad to call a topic (every pet, every landscape...).
GENERIC_TOPICS = {'animal', 'nature', 'cute', 'playful', 'colorful', 'unreal/funny'}
TOPIC_LABEL = {'mountain': 'volcano & mountain'}


def demo_topic_counts():
    """{person name: Counter(topic -> how many videos of it they liked)}
    for the demo characters in demo_users/."""
    out = {}
    if not os.path.isdir(DEMO_USERS_DIR):
        return out
    for fn in os.listdir(DEMO_USERS_DIR):
        if not fn.endswith('.json'):
            continue
        try:
            with open(os.path.join(DEMO_USERS_DIR, fn), 'r', encoding='utf-8') as f:
                u = json.load(f)
        except Exception:
            continue
        name = u.get('name') or fn[:-5].capitalize()
        c = Counter()
        for log in u.get('interaction_log', []):
            if log.get('type') != 'like':
                continue
            for t in {get_parent_tag(x) for x in log.get('tags', [])} - GENERIC_TOPICS:
                c[t] += 1
        out[name] = c
    return out


def collab_topic_score(video, people, counts):
    """Score for a Collaborative card: for each similar person who liked this
    video, how many videos of its topic they liked (only if at least
    TOPIC_MIN_LIKES). Returns (score, [{name, count, topic}])."""
    # The video's topics in its own tag order (its first tags say what it is
    # about: an ice-cream-on-the-beach video is food first, ocean second).
    topics = []
    for t in video.get('tags', []):
        pt = get_parent_tag(t)
        if pt not in GENERIC_TOPICS and pt not in topics:
            topics.append(pt)
    rows = []
    for name in people:
        c = counts.get(name) or Counter()
        best = next((t for t in topics if c.get(t, 0) >= TOPIC_MIN_LIKES), None)
        if best:
            rows.append({'name': name, 'count': c[best], 'topic': TOPIC_LABEL.get(best, best)})
    return sum(r['count'] for r in rows), rows


def main_topic(video):
    """A video's main topic: its first tag that names a real topic (its first
    tags say what it is about). 'animal', 'nature', 'cute'... are too broad to
    count; funny/unreal does count, because Humor is one of Mary's likes."""
    skip = GENERIC_TOPICS - {'unreal/funny'}
    for t in video.get('tags', []):
        pt = get_parent_tag(t)
        if pt not in skip:
            return pt
    return None


def content_about_mary(content_items, get_video, history=None, need=0):
    """Content-Based picks must be ABOUT something Mary likes (cats, space,
    humor, and ocean once she has liked 3). A bear floating on a river used to
    win on side tags ('animal' from her cat videos, 'river' counted as ocean).
    Keeps the order; others are added back only if fewer than `need` are left."""
    fams = mary_interest_families(history) | {'unreal/funny'}
    good = [c for c in content_items if main_topic(get_video(c)) in fams]
    if len(good) >= need:
        return good
    return good + [c for c in content_items if c not in good]


def lesson3_votes(user_id, history, dislikes, add_like=None, add_dislike=None):
    """Mary's likes and dislikes from the Lesson 3 Collaborative page are
    saved in the student's file, so going back to an earlier page (or
    jumping with the page numbers) never loses them. Adds the saved ones to
    history/dislikes in place, records a new vote if given."""
    if not user_id:
        return
    path = user_file(user_id)
    if not os.path.exists(path):
        return
    try:
        with open(path, 'r', encoding='utf-8') as f:
            ud = json.load(f)
    except Exception:
        return
    likes = ud.setdefault('lesson3_likes', [])
    dis = ud.setdefault('lesson3_dislikes', [])
    changed = False
    if add_like and add_like not in likes:
        likes.append(add_like); changed = True
        if add_like in dis:
            dis.remove(add_like)
    if add_dislike and add_dislike not in dis:
        dis.append(add_dislike); changed = True
        if add_dislike in likes:
            likes.remove(add_dislike)
    if changed:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(ud, f, indent=2)
    for v in likes:
        if v not in history:
            history.append(v)
    for v in dis:
        if v not in dislikes:
            dislikes.append(v)


def prefer_new_interests(collab_items, get_video, need=0, history=None):
    """Collaborative picks should show what similar people liked OUTSIDE
    Mary's current interests (ocean, volcanoes, food...), not more cats and
    space. Keeps that order; only if too few are left (fewer than `need`) are
    the in-interest ones added back at the end so the page never runs short."""
    fams = mary_interest_families(history)
    def is_new(item):
        return not ({get_parent_tag(t) for t in get_video(item).get('tags', [])} & fams)
    new = [c for c in collab_items if is_new(c)]
    if len(new) >= need:
        return new
    return new + [c for c in collab_items if not is_new(c)]
def user_file(user_id):
    return os.path.join(USERS_DIR, f"{user_id}.json")

INTEREST_IDEAS = [
    {'id': 'ocean',   'label': 'Ocean & calm nature',   'desc': 'Waves, beaches, peaceful water scenes'},
    {'id': 'space',   'label': 'Space & science',        'desc': 'Stars, rockets, astronauts, galaxies'},
    {'id': 'volcano', 'label': 'Volcano & mountains',    'desc': 'Lava, eruptions, dramatic earth'},
    {'id': 'animals', 'label': 'Funny animals',          'desc': 'Silly pets and funny creature videos'},
    {'id': 'art',     'label': 'Art & painting',         'desc': 'Colors, brushes, creative artwork'},
]

INTEREST_VIDEO_POOLS = {
    # Each pool: round1 and round2 each have 3 matching + 1 decoy video (Black Sedan / Microscope as decoys)
    'ocean': {
        'round1': ['39', '40', '5', '26'],       # Tropical Beach, Ocean Sunset, Ocean Wave, Cat Gym Grind Meme
        'round2': ['41', '38', '107', '66'],      # Birds on Beach, Coastal Bike Ride, Seagull, Microscope
    },
    'space': {
        'round1': ['33', '71', '95', '44'],       # Astronaut, Nebula, Earth+Milky Way, Panda Falling Through the Sky
        'round2': ['115', '1', '99', '66'],       # Rocket Launch, Satellite, Astronaut+Wave, Microscope
    },
    'volcano': {
        'round1': ['4', '100', '31', '36'],       # Volcano Ash, Lava Rivers, Billowing Clouds, Pets Interacting with Cartoon
        'round2': ['37', '22', '29', '66'],       # Mountain Lake, Lava Night, Mountain Meditation, Microscope
    },
    'animals': {
        'round1': ['25', '42', '62', '80'],       # Cat Dancing, Guinea Pig Skydiving, Dancing Dog, Titanic Selfie
        'round2': ['63', '30', '78', '66'],       # Sea Lions Morphing, Raccoon+Package, Bear+Banana, Microscope
    },
    'art': {
        'round1': ['68', '69', '74', '43'],       # Mixing Paint, Watercolor, Abstract Liquid, Winged Pig Flying with Eagle
        'round2': ['75', '70', '76', '66'],       # Drawing Tree, Clay Pottery, Cartoon Face, Microscope
    },
}

INTEREST_STEP6 = {
    # Videos must NOT appear in the corresponding INTEREST_VIDEO_POOLS rounds
    # exploit = matches known interest (no discovery), good_explore = related but new, bad_explore = unrelated
    'ocean': {
        'videos': ['9', '53', '26'],    # Colorful Fish, Massive Waterfall, Cat Gym Grind Meme
        'correct': '53',
        'video_types': {
            '9':  {'type': 'exploit',      'label': 'Exploitation',    'explanation': 'Colorful fish swimming over coral is directly in the ocean profile. The algorithm already knows this territory — safe exploitation, no new discovery.'},
            '53': {'type': 'good_explore', 'label': 'Smart Exploration','explanation': 'A massive waterfall is still water and nature but a brand new setting. The algorithm is exploring nearby territory — connected but fresh!'},
            '26': {'type': 'bad_explore',  'label': 'Bad Exploration',  'explanation': 'A cat working out at the gym has nothing to do with ocean or nature. This completely ignores the profile — random exploration.'},
        },
    },
    'space': {
        'videos': ['16', '34', '44'],   # Asteroid Colliding, Astronaut on Moon, Panda Falling Through the Sky
        'correct': '34',
        'video_types': {
            '16': {'type': 'exploit',      'label': 'Exploitation',    'explanation': 'An asteroid colliding with Earth is very much in the space/cosmos profile. The algorithm is staying in known territory — exploitation.'},
            '34': {'type': 'good_explore', 'label': 'Smart Exploration','explanation': 'An astronaut falling on the Moon features the known astronaut interest but in a new unexpected setting. Smart exploration!'},
            '44': {'type': 'bad_explore',  'label': 'Bad Exploration',  'explanation': 'A panda falling through the sky has nothing to do with space or science. This completely ignores the profile.'},
        },
    },
    'volcano': {
        'videos': ['21', '28', '36'],   # Stylized Golden Volcano, Eagle Over Mountains, Pets Interacting with Cartoon
        'correct': '28',
        'video_types': {
            '21': {'type': 'exploit',      'label': 'Exploitation',    'explanation': 'A stylized golden volcano is still very much in the volcano profile. The algorithm is recommending more of what it already knows — exploitation.'},
            '28': {'type': 'good_explore', 'label': 'Smart Exploration','explanation': 'Eagle Flying Over Mountains brings in the mountain connection but adds a wildlife element not yet tried. Connected but fresh — smart exploration!'},
            '36': {'type': 'bad_explore',  'label': 'Bad Exploration',  'explanation': 'Pets watching cartoons has nothing to do with volcanoes or mountains. This completely ignores the profile.'},
        },
    },
    'animals': {
        'videos': ['35', '10', '80'],   # Cat and Mouse Cartoon, Meerkats, Titanic Selfie
        'correct': '10',
        'video_types': {
            '35': {'type': 'exploit',      'label': 'Exploitation',    'explanation': 'Cats and mice doing funny things is exactly what the profile says the user likes. The algorithm is playing it safe — pure exploitation.'},
            '10': {'type': 'good_explore', 'label': 'Smart Exploration','explanation': 'Meerkats in a desert is a new animal species in a new setting. Still animals and interesting, but a fresh angle — smart exploration!'},
            '80': {'type': 'bad_explore',  'label': 'Bad Exploration',  'explanation': 'A vintage selfie on the Titanic has nothing to do with animals. This completely ignores the profile.'},
        },
    },
    'art': {
        'videos': ['72', '51', '43'],   # Children Clay Pottery, Butterflies in Garden, Winged Pig Flying with Eagle
        'correct': '51',
        'video_types': {
            '72': {'type': 'exploit',      'label': 'Exploitation',    'explanation': 'Children making clay pottery is still art and crafting. The algorithm is recommending more of what the user already likes — exploitation.'},
            '51': {'type': 'good_explore', 'label': 'Smart Exploration','explanation': 'Butterflies in a Colorful Garden is visually vibrant and connected to the love of color, but from a nature angle not yet in the profile. Smart exploration!'},
            '43': {'type': 'bad_explore',  'label': 'Bad Exploration',  'explanation': 'A winged pig flying past an eagle has nothing to do with art or painting. This completely ignores the profile.'},
        },
    },
}

INTEREST_STEP7 = {
    'ocean': {
        'video': '107',
        'hint': "A seagull flying over ocean waves has an ocean connection, but calm beach scenes vs. active wildlife shows that similar users are not identical!",
    },
    'space': {
        'video': '1',
        'hint': "Satellite Orbiting Earth is very close to the core space interest. When similar users and your own profile agree, confidence in a recommendation goes up!",
    },
    'volcano': {
        'video': '28',
        'hint': "Eagle Flying Over Mountains has the mountain tag, but dramatic earth and lava vs. birds shows that overlapping tags can mean very different content!",
    },
    'animals': {
        'video': '61',
        'hint': "A bear family crossing a mountain road is an animal video, but wildlife documentaries vs. funny animals shows that similar users can suggest the wrong tone!",
    },
    'art': {
        'video': '58',
        'hint': "A green sprout growing from a seed is visually interesting, but science and nature vs. art and painting shows that similar users can cross-suggest content that is not quite right!",
    },
}

INTEREST_RESULTS = {
    'ocean': "You built an ocean and nature profile. The algorithm can exploit calm beach and water content, and explore nearby ideas like coastal activities or waterfall videos. Collaborative filtering can help surface ocean content, but ocean means different things to different users.",
    'space': "You built a space and science profile. The algorithm can exploit astronaut and galaxy content, and explore nearby ideas like astronauts in unusual settings. Collaborative filtering reinforces space content when similar users agree, giving the algorithm extra confidence.",
    'volcano': "You built a volcano and mountains profile. The algorithm can exploit dramatic earth content, and explore nearby territory like snowy mountain landscapes. Collaborative filtering can surface mountain-tagged videos, but mountain can mean dramatic eruptions to one user and peaceful hikes to another.",
    'animals': "You built a funny animals profile. The algorithm can exploit silly cat and dog content, and explore nearby territory like other funny animals in unexpected situations. Collaborative filtering can surface new animals, but the humor factor needs to be there!",
    'art': "You built an art and painting profile. The algorithm can exploit creative and colorful content, and explore nearby territory like visually striking nature or design. Collaborative filtering can surface beautiful content, but visual is not always the same as artistic.",
}

BUILD_SCENARIOS = {
    'ava': {
        'name': 'Ava',
        'image': 'Ava.png',
        'true_interest_id': 'art',
        'interest_label': 'Art & painting',
        'description': 'Loves art, painting, drawing, and anything colorful and creative.',
        'tags': ['art', 'painting', 'drawing', 'colorful', 'creative'],
        'step6_videos': ['68', '51', '43'],
        'step6_correct': '51',
        'step6_hint': "Butterflies in a Colorful Garden is the smartest choice. It is visually vibrant and beautiful, connected to Ava's love of color and aesthetics, but from a nature angle she has not seen yet. The paint video is exploitation. The sedan has nothing to do with art.",
        'step7_video': '58',
        'step7_hint': "A green sprout growing from a seed is a beautiful timelapse, but it is science and nature, not art or painting. Similar users can cross-suggest visually interesting content that is not quite the right match!",
        'results_lesson': "You built Ava's profile around creative and colorful content. The algorithm can exploit her love of painting and can explore nearby territory like visually striking nature or design. Collaborative filtering can surface beautiful content, but 'visual' is not always the same as 'artistic'.",
    },
    'leo': {
        'name': 'Leo',
        'image': 'Leo.png',
        'true_interest_id': 'animals',
        'interest_label': 'Funny animals',
        'description': 'Loves silly, funny animal videos, especially cats doing impossible things.',
        'tags': ['animal', 'funny', 'cat', 'unreal'],
        'rating_video_ids': ['25', '42', '62', '63', '80', '71', '39', '29'],
        'matching_ids': ['25', '42', '62', '63'],
        'step6_videos': ['25', '30', '80'],
        'step6_correct': '30',
        'step6_hint': "Raccoon Inspecting a Delivery Package is the smartest choice. It is a new animal species in a funny situation, exploration that is still connected to Leo's profile. The cat video is pure exploitation. The sedan has nothing to do with funny animals.",
        'step7_video': '61',
        'step7_hint': "A bear family crossing a mountain road is an animal video, but Leo likes funny animals doing silly things, not wildlife documentaries. Similar users can suggest new content, but 'animal' can mean very different things!",
        'results_lesson': "You built Leo's profile around funny animal content. The algorithm can exploit his love of silly cats and dogs, and explore nearby territory like other funny animals in unexpected situations. Collaborative filtering can surface new animals, but make sure the humor factor is actually there!",
    },
    'mia': {
        'name': 'Mia',
        'image': 'Mia.png',
        'true_interest_id': 'ocean',
        'interest_label': 'Ocean & calm nature',
        'description': 'Loves calm beaches, ocean sunsets, and peaceful water scenes.',
        'tags': ['ocean', 'water', 'beach', 'nature', 'sunset'],
        'step6_videos': ['39', '38', '26'],
        'step6_correct': '38',
        'step6_hint': "Coastal Bike Ride at Twilight is the smartest choice. It is still ocean and nature (Mia's core interest) but from a new activity angle. The beach video is exploitation (she already likes it), and the sedan has nothing to do with her profile.",
        'step7_video': '107',
        'step7_hint': "A seagull flying over ocean waves has an ocean connection, but Mia prefers calm beach scenes over wildlife action. Similar users are not identical!",
        'results_lesson': "You built Mia's profile by spotting her ocean and nature interest. The algorithm can exploit what she loves (beach sunsets) and explore nearby ideas like coastal biking or waterfall videos. Collaborative filtering can help surface ocean content, but 'ocean' means different things to different users.",
    },
    'sam': {
        'name': 'Sam',
        'image': 'Sam.png',
        'true_interest_id': 'space',
        'interest_label': 'Space & science',
        'description': 'Loves space, astronauts, rockets, and the universe.',
        'tags': ['space', 'science', 'astronaut', 'universe', 'rocket'],
        'rating_video_ids': ['33', '71', '95', '115', '44', '66', '39', '25'],
        'matching_ids': ['33', '71', '95', '115'],
        'step6_videos': ['95', '99', '44'],
        'step6_correct': '99',
        'step6_hint': "Astronaut Walking Near a Massive Wave is the smartest choice. The astronaut is in an unexpected setting, so the algorithm is exploring while still using Sam's known interest in astronauts. Earth and Milky Way is pure exploitation. The sedan has no connection.",
        'step7_video': '1',
        'step7_hint': "Satellite Orbiting Earth is very close to Sam's core interest. This is almost exploitation rather than a similar-user discovery. When similar users and your own profile agree, confidence in a recommendation goes up!",
        'results_lesson': "You built Sam's profile around space and science. The algorithm can exploit his love of astronauts and galaxies, and explore nearby ideas like astronauts in unusual settings. Collaborative filtering reinforces space content when similar users agree, and that agreement gives the algorithm extra confidence.",
    },
    'zoe': {
        'name': 'Zoe',
        'image': 'Zoe.png',
        'true_interest_id': 'volcano',
        'interest_label': 'Volcano & mountains',
        'description': 'Loves dramatic earth videos, volcanoes, mountains, lava, and landscapes.',
        'tags': ['volcano', 'mountain', 'earth', 'nature', 'lava'],
        'rating_video_ids': ['4', '100', '31', '37', '36', '66', '25', '39'],
        'matching_ids': ['4', '100', '31', '37'],
        'step6_videos': ['100', '29', '36'],
        'step6_correct': '29',
        'step6_hint': "Meditating Before a Snowy Mountain is the smartest choice. It is mountain and nature (Zoe's territory) but adds a human element the algorithm has not explored yet. Glowing Lava Rivers is pure exploitation. The sedan has no connection.",
        'step7_video': '28',
        'step7_hint': "Eagle Flying Over Mountains has the mountain tag, but Zoe is interested in dramatic earth and lava, not birds. Similar users can point toward overlapping tags, but the tone and content can be very different!",
        'results_lesson': "You built Zoe's profile around dramatic earth and mountain content. The algorithm can exploit her love of volcanoes and explore nearby territory like snowy mountain landscapes. Collaborative filtering can surface mountain-tagged videos, but 'mountain' means dramatic eruptions to one user and peaceful hikes to another.",
    },
}

CHALLENGE_SCENARIOS = {
    # ZOE: Feed Got Stuck (exploit/explore balance)
    # Lesson: too much exploitation on volcano creates a stuck feed.
    # Phase 1 broken = other intense eruption videos that narrowed the profile.
    # Phase 1 correct = volcano + mountain + nature (Zoe's broader taste).
    # Phase 2: 100=exploit, 31=good explore, 79=bad explore.
    'zoe': {
        'name': 'Zoe',
        'emoji': '\U0001f469\U0001f3fc\u200d\U0001f9b0',
        'image': 'Zoe.png',
        'true_likes': ['volcano', 'mountain', 'earth', 'nature'],
        'problem': "Zoe loves earth and nature videos, especially volcanoes and mountains. The algorithm learned this and started showing her more volcano videos. At first she was happy, but now her feed is getting stuck with too many similar eruption videos!",
        'hint_dislike': "This does not match Zoe's volcano, mountain, earth, or nature interests.",
        'hint_like': "This fits Zoe's interest in volcanoes, mountains, or nature, keep it!",
        # broken = other volcano eruption videos that made the feed too repetitive
        'broken_like_ids': ['32', '22', '131'],
        # correct = broader earth/mountain/nature profile
        'correct_like_ids': ['4', '28', '37'],
        # Phase 2 -- Explore vs Exploit

        'phase2_ids': ['100', '31', '162'],
        'phase2_correct': {'100': 'exploit', '31': 'exploit', '162': 'bad_explore'},
        'phase2_exploit_hint': "The algorithm is using something Zoe already likes, volcanoes and mountains, showing more of what it knows works.",
        'phase2_explore_hint': "Not all exploration is equal: it should be new, but still connected to what Zoe likes.",
        'phase2_good_explore_hint': "Clouds over a snowy peak is still mountains and nature, just something Zoe hasn't seen yet. New, but connected.",
        'phase2_bad_explore_hint': "A dancing taco has nothing to do with earth or nature. Exploring is good, but this is a wild guess, not a smart one.",
        'phase2_wrong_exploit': "Not quite. This is new territory for Zoe. The algorithm is uncertain here, it should explore, not exploit.",
        'phase2_wrong_explore': "Not quite. This video directly matches Zoe's volcano and nature interests, sthe algorithm already knows she likes this. That is exploitation.",
        # Collaborative filtering reference (for results screen)
        'collab_video_id': '39',
        'collab_hint': "Similar users can give useful hints, but similar does not mean identical!",
        'collab_yes': "Fair call. It is nature, and someone with Zoe's taste enjoyed it, that is exactly the bet collaborative filtering makes. Just watch whether she actually likes calm beaches; so far she has only rated dramatic earth.",
        'collab_no': "Good instinct. Zoe's likes are volcanoes and mountains, dramatic earth, not calm water. A shared 'nature' tag is a thin reason to recommend something.",
        'collab_maybe': "Exactly right. Sharing 'nature' is a real signal, but a quiet beach is a long way from an eruption. The honest answer is to show it once and see what Zoe does.",
        'results_lesson': "Zoe's feed got stuck because the algorithm exploited her volcano interest too hard. A balanced algorithm would sometimes explore, showing mountain hikes or forest videos, to keep her feed fresh. Collaborative filtering found a beachy video from a similar user, but similar does not mean identical: Zoe wants dramatic earth, not calm beaches!",
    },

    # SAM: Feed Got Too Broad (tag-matching limitation)
    # Lesson: same tag ('science') does not always mean same interest.
    # Phase 1 broken = lab/microscope videos tagged 'science' but wrong kind.
    # Phase 1 correct = space/astronaut/rocket videos.
    # Phase 2: 95=exploit, 99=good explore (bridge), 79=bad explore.
    'sam': {
        'name': 'Sam',
        'emoji': '\U0001f9d2\U0001f3fe',
        'image': 'Sam.png',
        'true_likes': ['space', 'science', 'astronaut', 'universe', 'rocket'],
        'problem': "Sam likes space and science videos, rockets, astronauts, planets, and galaxies. The algorithm learned that Sam likes 'science,' but then started recommending general lab and microscope videos. Now Sam's feed feels too broad and less focused on the kind of science he really enjoys!",
        'hint_dislike': "This does not match Sam's space, astronaut, rocket, or universe interests. Just because it is tagged 'science' does not mean it fits Sam!",
        'hint_like': "This fits Sam's interest in space, astronauts, rockets, or the universe, keep it!",
        # broken = lab/microscope videos wrongly matched by the 'science' tag
        'broken_like_ids': ['66', '67', '64'],
        # correct = true space/astronaut/rocket videos
        'correct_like_ids': ['33', '71', '115'],
        # Phase 2 -- Explore vs Exploit
        'phase2_ids': ['95', '99', '62'],
        'phase2_correct': {'95': 'exploit', '99': 'exploit', '62': 'bad_explore'},
        'phase2_exploit_hint': "The algorithm is using Sam's known interest in space and universe videos, showing more of what it already knows works.",
        'phase2_explore_hint': "Not all exploration is equal: it should be new, but still connected to what Sam likes.",
        'phase2_good_explore_hint': "An astronaut near a giant wave is still space, just a setting Sam has never seen. New, but connected.",
        'phase2_bad_explore_hint': "A dancing dog in a fedora has nothing to do with space. Exploring is good, but this is a wild guess, not a smart one.",
        'phase2_wrong_exploit': "Not quite. This is new territory for Sam. The algorithm is uncertain here -- it should explore, not exploit.",
        'phase2_wrong_explore': "Not quite. This video directly matches Sam's space and universe interests -- the algorithm already knows he likes this. That is exploitation.",
        # Collaborative filtering reference (for results screen)
        'collab_video_id': '28',
        'collab_hint': "Similar users can give useful hints, but similar does not mean identical!",
        'collab_yes': "Fair call. Someone who loves space, just like Sam, enjoyed this, and sweeping views from above are not so far from what he likes about space.",
        'collab_no': "Good instinct. Everything Sam has rated is space: astronauts, rockets, galaxies. An eagle over mountains shares none of that.",
        'collab_maybe': "Exactly right. The only reason to show this is that someone with similar taste liked it. That is a real signal, but a weak one when the video shares nothing with Sam's own interests.",
        'results_lesson': "Sam's feed got too broad because 'science' is a wide tag that matches both space videos and lab/microscope videos. Good tag-matching needs to look at context, not just labels. Collaborative filtering tried to connect Sam to Zoe because both have some 'earth' interest, but Sam's earth is from orbit, not from the ground. Tags and similar-user data both need careful interpretation!",
    },
}


# ── Session progress tracking ──
STEP_LESSON = {
    'guided_intro0':    (1, 'The Video Universe'),
    'guided_exploration':(1, 'The Video Universe'),
    'guided_intro_2':   (1, 'The Video Universe'),
    'guided_intro_3':   (1, 'The Video Universe'),
    'guided_intro_4':   (1, 'The Video Universe'),
    'guided_build':     (1, 'Build a Profile'),
    'guided_intro_5':   (2, 'Exploit vs Explore'),
    'guided_intro_6':   (2, 'Exploit vs Explore'),
    'guided_exploit':   (2, 'Exploit vs Explore'),
    'guided_intro_7':   (2, 'Exploit vs Explore'),
    'guided_balance':   (2, 'Exploit vs Explore'),
    'guided_explore':   (3, 'Collaborative Filtering'),
    'guided_collab_slider': (3, 'Collaborative Filtering'),
    'guided_collab':    (3, 'Collaborative Filtering'),
    'guided_intro_8':   (3, 'Collaborative Filtering'),
}


LESSON_TAKEAWAYS = {
    1: 'Platforms build a recommendation profile from the videos a user likes and dislikes, even a few signals change everything.',
    2: 'Algorithms must balance exploiting known favourites and exploring new content. Too much of either causes problems.',
    3: 'Collaborative filtering finds users with similar taste and borrows their ratings, powerful, but it can go wrong.',
}
# Every guided page, in order, per lesson. Used to resume a student on the
# exact page they left rather than at the start of the lesson.
LESSON_PAGES = {
    1: ['guided_exploration', 'guided_intro_1', 'guided_intro_2', 'guided_intro_3',
        'guided_intro_4', 'guided_build', 'guided_exploration_complete',
        'guided_intro_5_page', 'guided_lesson1_end'],
    2: ['guided_intro_6', 'guided_control', 'guided_exploit', 'guided_balance',
        'guided_quiz2', 'guided_map', 'guided_lesson2_end'],
    3: ['guided_lesson3_intro', 'guided_lesson3_qz1', 'guided_content_filtering',
        'guided_intro_7', 'guided_collab_slider', 'guided_collab',
        'guided_intro_8', 'guided_lesson3_end', 'guided_lesson3_done'],
}
PAGE_LESSON = {ep: n for n, eps in LESSON_PAGES.items() for ep in eps}

LESSON_START = {
    1: 'guided_exploration',      # Lesson 1 page 1 - "This is Mary"
    2: 'guided_intro_6',          # Lesson 2 page 1 - Exploit vs Explore intro
    3: 'guided_lesson3_intro',    # Lesson 3 page 1 - Collaborative intro
}

def save_progress(user_id, endpoint, mode):
    if not user_id:
        return
    p = user_file(user_id)
    if not os.path.exists(p):
        return
    lesson_num, lesson_name = STEP_LESSON.get(endpoint, (1, 'The Video Universe'))
    with open(p, 'r', encoding='utf-8') as f:
        ud = json.load(f)
    ud['last_lesson_num']  = lesson_num
    ud['last_lesson_name'] = lesson_name
    ud['last_mode']        = mode

    with open(p, 'w', encoding='utf-8') as f:
        json.dump(ud, f, indent=2)

@app.after_request
def _remember_page(response):
    """Record the guided page a student is on, so they resume exactly there.

    This runs for every request rather than relying on each route to call
    save_progress -- guided_build never did, which meant leaving on Lesson 1
    page 6 resumed you on page 5.
    """
    try:
        if (request.method != 'GET' or response.status_code != 200
                or request.endpoint not in PAGE_LESSON):
            return response
        user_id = request.args.get('user_id')
        if not user_id:
            return response
        p = user_file(user_id)
        if not os.path.exists(p):
            return response
        with open(p, 'r', encoding='utf-8') as f:
            ud = json.load(f)
        # Resume where they actually left off -- the last page they had open,
        # even if they had gone back to re-read it. Landing them further ahead
        # would drop them onto a page they may not remember.
        ud['last_page']        = request.endpoint
        ud['last_page_lesson'] = PAGE_LESSON[request.endpoint]

        # Furthest page reached in each lesson, for the page-number bar:
        # every page up to this one can be revisited.
        lesson = PAGE_LESSON[request.endpoint]
        idx = LESSON_PAGES[lesson].index(request.endpoint)
        furthest = ud.get('furthest_page', {})
        if idx > furthest.get(str(lesson), -1):
            furthest[str(lesson)] = idx
        ud['furthest_page'] = furthest
        # Pages actually opened, per lesson: these are green in the page bar.
        visited = ud.get('visited_pages', {})
        seen = visited.setdefault(str(lesson), [])
        if request.endpoint not in seen:
            seen.append(request.endpoint)
        ud['visited_pages'] = visited

        # Mary's profile is saved from wherever they are, so an edit made on a
        # page they went back to still sticks.
        if 'history' in request.args or 'dislikes' in request.args:
            ud['last_history']  = request.args.getlist('history')
            ud['last_dislikes'] = request.args.getlist('dislikes')

        with open(p, 'w', encoding='utf-8') as f:
            json.dump(ud, f, indent=2)
    except Exception:
        pass   # never let progress-saving break a page
    return response


@app.context_processor
def inject_lesson_nav():
    """Page-number bar shown at the top of every guided lesson page.

    Every page number is a link, so students can jump to any page. All
    numbers are white; a page turns green only after the student finishes
    its activity and clicks Next. That is remembered in the browser
    (static/progress.js, localStorage), not on the server: there are no
    logins and nothing is saved about the student. Links carry Mary's
    current ratings so her profile follows the student.
    """
    try:
        ep = request.endpoint
        if ep not in PAGE_LESSON:
            return {'lesson_nav': None}
        lesson = PAGE_LESSON[ep]
        pages = LESSON_PAGES[lesson]
        cur = pages.index(ep)
        mode = request.args.get('mode', 'beginner')
        history = request.args.getlist('history')
        dislikes = request.args.getlist('dislikes')
        items = []
        for i, page in enumerate(pages):
            if i == cur:
                items.append({'num': i + 1, 'id': page, 'state': 'current', 'url': None})
            else:
                items.append({'num': i + 1, 'id': page, 'state': 'link',
                              'url': url_for(page, mode=mode, history=history,
                                             dislikes=dislikes)})
        return {'lesson_nav': {
            'lesson': lesson,
            'current': cur + 1,
            'current_id': ep,
            'total': len(pages),
            'pages': items,
            'toc_url': url_for('guided_dashboard', mode=mode),
        }}
    except Exception:
        return {'lesson_nav': None}   # never let the nav bar break a page


def mark_lesson_done(user_id, lesson_num, history=None, dislikes=None):
    """Record that a lesson is finished (for the dashboard's done/locked state)."""
    if not user_id:
        return
    p = user_file(user_id)
    if not os.path.exists(p):
        return
    with open(p, 'r', encoding='utf-8') as f:
        ud = json.load(f)
    done = ud.get('completed_lessons', [])
    if lesson_num not in done:
        done.append(lesson_num)
    ud['completed_lessons'] = done
    if history:
        ud['mary_history'] = history
    if dislikes:
        ud['mary_dislikes'] = dislikes
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(ud, f, indent=2)

@app.route('/')
def start():
    return render_template('start.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/challenge')
def challenge_pick():
    return render_template('challenge_pick.html')

@app.route('/challenge/<character>')
def challenge_game(character):
    scenario = CHALLENGE_SCENARIOS.get(character)
    if not scenario:
        return redirect(url_for('challenge_pick'))

    all_ids = scenario['broken_like_ids'] + scenario['correct_like_ids']
    videos_for_challenge = [v for v in VIDEOS if str(v['id']) in all_ids]

    # Build initial broken tag weights (from wrongly-liked videos)
    broken_tags = Counter()
    for v in videos_for_challenge:
        if str(v['id']) in scenario['broken_like_ids']:
            for tag in v.get('tags', []):
                broken_tags[tag] += 1

    # Phase 2: explore vs exploit videos
    phase2_ids = scenario.get('phase2_ids', [])
    phase2_videos = [v for v in VIDEOS if str(v['id']) in phase2_ids]

    # Phase 3: collaborative filtering video
    collab_id = scenario.get('collab_video_id', '')
    collab_video = next((v for v in VIDEOS if str(v['id']) == str(collab_id)), None)

    return render_template(
        'challenge_game.html',
        scenario=scenario,
        character=character,
        videos_for_challenge=videos_for_challenge,
        broken_tags=dict(broken_tags),
        phase2_videos=phase2_videos,
        collab_video=collab_video,
    )

@app.route('/challenge/build')
def challenge_build():
    all_needed_ids = set()
    for pool in INTEREST_VIDEO_POOLS.values():
        all_needed_ids.update(pool['round1'])
        all_needed_ids.update(pool['round2'])
    for step6 in INTEREST_STEP6.values():
        all_needed_ids.update(step6['videos'])
    for step7 in INTEREST_STEP7.values():
        all_needed_ids.add(step7['video'])
    build_videos = {str(v['id']): v for v in VIDEOS if str(v['id']) in all_needed_ids}
    return render_template(
        'challenge_build.html',
        build_scenarios=BUILD_SCENARIOS,
        build_videos=build_videos,
        interest_ideas=INTEREST_IDEAS,
        interest_video_pools=INTEREST_VIDEO_POOLS,
        interest_step6=INTEREST_STEP6,
        interest_step7=INTEREST_STEP7,
        interest_results=INTEREST_RESULTS,
    )


@app.route('/guided_intro_1')
def guided_intro_1():
    mode    = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_intro_1', mode)
    prev_link = url_for('guided_exploration', mode=mode, user_id=user_id)
    next_link = url_for('guided_intro_2', mode=mode, user_id=user_id)
    return render_template('guided_intro_1.html', prev_url=prev_link, next_url=next_link)

@app.route('/guided')
def guided_exploration():
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_exploration', mode)
    prev_link = url_for('guided_dashboard', user_id=user_id, mode=mode)
    next_link = url_for('guided_intro_1', mode=mode, user_id=user_id)
    return render_template('guided_intro0.html', prev_url=prev_link, next_url=next_link)

@app.route('/guided_2')
def guided_intro_2():
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    prev_link = url_for('guided_intro_1', user_id=user_id, mode=mode)
    save_progress(user_id, 'guided_intro0', mode)
    next_link = url_for('guided_intro_3', mode=mode, user_id=user_id)
    return render_template('guided_intro_2.html', prev_url=prev_link, next_url=next_link)

@app.route('/guided_3')
def guided_intro_3():
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_intro0', mode)
    prev_link = url_for('guided_intro_2', mode=mode, user_id=user_id)
    next_link = url_for('guided_intro_4', mode=mode, user_id=user_id)
    return render_template('guided_intro_3.html', prev_url=prev_link, next_url=next_link)

## ── Mary's 8 profile videos ──
# Put the 4 ids of videos Mary LIKES (cats + space) and the 4 she DISLIKES (dogs).
MARY_LIKE_IDS    = ['112', '114', '7', '115', '71', '135']   # <-- LIKE ids (cats + 2 space: 115 Rocket, 71 Nebula)
MARY_DISLIKE_IDS = ['116', '117', '119']   # <-- your 4 DISLIKE ids
MARY_VIDEO_IDS   = MARY_LIKE_IDS + MARY_DISLIKE_IDS


def mary_interaction_log(history, dislikes):
    """Mary's interaction history for the panel on the lesson pages, built
    from the ratings in the page's URL (there are no student files). Her
    Lesson 1 videos come first, then what the student rated for her on the
    later pages, newest last, so every new Like or Dislike shows up at the
    bottom of the list right away."""
    def entry(vid_id, kind):
        v = next((x for x in VIDEOS if str(x['id']) == str(vid_id)), None)
        if not v:
            return None
        return {'title': v['title'], 'type': kind, 'video_path': v['filename'],
                'tags': v.get('tags', [])}
    likes = [str(h) for h in history]
    dis = [str(d) for d in dislikes if str(d) not in likes]
    order = ([(i, 'like') for i in MARY_LIKE_IDS if i in likes] +
             [(i, 'dislike') for i in MARY_DISLIKE_IDS if i in dis] +
             [(i, 'like') for i in likes if i not in MARY_LIKE_IDS] +
             [(i, 'dislike') for i in dis if i not in MARY_DISLIKE_IDS])
    seen, out = set(), []
    for i, kind in order:
        if i in seen:
            continue
        seen.add(i)
        e = entry(i, kind)
        if e:
            out.append(e)
    return out


@app.route('/guided_4')
def guided_intro_4():
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    prev_link = url_for('guided_intro_3', user_id=user_id, mode=mode)
    save_progress(user_id, 'guided_intro0', mode)
    next_link = url_for('guided_build', user_id=user_id, mode=mode)
    return render_template('guided_intro_4.html', prev_url=prev_link, next_url=next_link)


@app.route('/guided_exploration_complete')
def guided_exploration_complete():
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')
    history  = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    prev_link = url_for('guided_build', user_id=user_id, mode=mode, history=history, dislikes=dislikes)
    save_progress(user_id, 'guided_exploration_complete', mode)
    mark_lesson_done(user_id, 1, history, dislikes)   # Lesson 1 finished
    next_lesson_url = url_for('guided_intro_5_page', mode=mode, user_id=user_id,
                              history=history, dislikes=dislikes)
    dashboard_url = url_for('guided_dashboard', user_id=user_id, mode=mode)
    return render_template('guided_lesson1_complete.html', prev_url=prev_link,
        next_lesson_url=next_lesson_url,
        dashboard_url=dashboard_url,
    )

@app.route('/guided_build', methods=['GET'])
def guided_build():
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')
    history  = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    picked   = request.args.get('video_id')
    vote     = request.args.get('vote')
    prev_link = url_for('guided_intro_4', user_id=user_id, mode=mode, history=history, dislikes=dislikes)

    # Fresh start of "Build Mary's Profile": no vote yet and nothing rated.
    # Clear any leftover interaction history from a previous session so the
    # history panel starts empty and fills only with what the student rates.
    if user_id and not picked and not history and not dislikes:
        p = user_file(user_id)
        if os.path.exists(p):
            with open(p, 'r', encoding='utf-8') as f2:
                ud = json.load(f2)
            ud['interaction_log'] = []
            with open(p, 'w', encoding='utf-8') as f2:
                json.dump(ud, f2, indent=2)

    # record the vote — but only if it matches how Mary actually feels
    if picked:
        video = next((v for v in VIDEOS if str(v['id']) == picked), None)
        correct = 'like' if picked in MARY_LIKE_IDS else 'dislike'
        if video and vote == correct:
            # Only a first rating counts. Reloading the page (the vote is in
            # the URL) or a double click used to add the same video to the
            # history panel again.
            is_new = picked not in history and picked not in dislikes
            if vote == 'like' and picked not in history:
                history.append(picked)
            elif vote == 'dislike' and picked not in dislikes:
                dislikes.append(picked)
            if user_id and is_new:
                p = user_file(user_id)
                if os.path.exists(p):
                    with open(p, 'r', encoding='utf-8') as f2:
                        ud = json.load(f2)
                    ud.setdefault('interaction_log', []).append({
                        'title': video['title'], 'type': vote,
                        'video_path': video['filename'], 'tags': video['tags']
                    })
                    with open(p, 'w', encoding='utf-8') as f2:
                        json.dump(ud, f2, indent=2)

    rated = set(history) | set(dislikes)
    remaining = [vid for vid in MARY_VIDEO_IDS if vid not in rated]

    likes_tags    = Counter(t for v in VIDEOS if str(v['id']) in history  for t in v.get('tags', []))
    dislikes_tags = Counter(t for v in VIDEOS if str(v['id']) in dislikes for t in v.get('tags', []))
    all_tags = sorted(
        set(likes_tags) | set(dislikes_tags),
        key=lambda t: likes_tags.get(t, 0) - dislikes_tags.get(t, 0),
        reverse=True,
    )
    chart_data = {
        'labels': all_tags,
        'likes_data': [likes_tags.get(t, 0) for t in all_tags],
        'dislikes_data': [-dislikes_tags.get(t, 0) for t in all_tags],
    }

    interaction_log = mary_interaction_log(history, dislikes)

    common = dict(history=history, dislikes=dislikes, user_id=user_id, mode=mode,
                  chart_data=chart_data, interaction_log=interaction_log,
                  total=len(MARY_VIDEO_IDS), done=len(MARY_VIDEO_IDS) - len(remaining))

    if not remaining:
        shown = request.args.getlist('shown')
        cards = []
        for sid in shown:
            vobj = next((v for v in VIDEOS if str(v['id']) == sid), None)
            if vobj:
                cards.append({'video': vobj, 'active': False, 'mary': str(vobj['id']) in MARY_VIDEO_IDS})
        next_url = url_for('guided_exploration_complete', user_id=user_id, mode=mode,
                           history=history, dislikes=dislikes)
        return render_template('guided_build.html', prev_url=prev_link, cards=cards, finished=True,
                               next_url=next_url, **common)

    n_active = min(random.choice([1, 2]), len(remaining))
    active_ids = random.sample(remaining, n_active)
    distractor_pool = [v for v in VIDEOS
                       if str(v['id']) not in MARY_VIDEO_IDS and str(v['id']) not in rated]
    distractors = random.sample(distractor_pool, min(3 - n_active, len(distractor_pool)))

    cards = [{'video': next(v for v in VIDEOS if str(v['id']) == vid),
              'active': True,
              'correct': 'like' if vid in MARY_LIKE_IDS else 'dislike'}
             for vid in active_ids]
    cards += [{'video': v, 'active': False} for v in distractors]
    random.shuffle(cards)

    return render_template('guided_build.html', prev_url=prev_link, cards=cards, finished=False,
                           next_url=None, **common)

@app.route('/guided_5')
def guided_intro_5_page():
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    prev_link = url_for('guided_exploration_complete', user_id=user_id, mode=mode, history=history, dislikes=dislikes)
    save_progress(user_id, 'guided_intro_5', mode)
    next_link = url_for('guided_lesson1_end', mode=mode, user_id=user_id,
                        history=history, dislikes=dislikes)
    return render_template('guided_intro_5.html', prev_url=prev_link, next_url=next_link)

@app.route('/guided_lesson1_end')
def guided_lesson1_end():
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    next_link = url_for('guided_intro_6', mode=mode, user_id=user_id,
                        history=history, dislikes=dislikes)
    return render_template('guided_lesson1_end.html', next_url=next_link)

@app.route('/guided_6')
def guided_intro_6():
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_build', mode)
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    prev_link = url_for('guided_intro_5_page', user_id=user_id, mode=mode, history=history, dislikes=dislikes)
    next_link = url_for('guided_control', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_intro_6.html', prev_url=prev_link, next_url=next_link)


@app.route('/guided_control')
def guided_control():
    # "You're in control" experiment page: students try the slider and Generate
    # real recommendations (real videos + real tags) before the main activity.
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_exploit', mode)
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    prev_link = url_for('guided_intro_6', user_id=user_id, mode=mode, history=history, dislikes=dislikes)

    # Use Mary's Lesson 1 profile as the baseline so the tag colours match.
    for mid in MARY_LIKE_IDS:
        if mid not in history:
            history.append(mid)
    for mid in MARY_DISLIKE_IDS:
        if mid not in dislikes:
            dislikes.append(mid)

    tw = Counter()
    for vid_id in history:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for tag in vid.get('tags', []):
                tw[get_parent_tag(tag)] += 1
    for vid_id in dislikes:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for tag in vid.get('tags', []):
                tw[get_parent_tag(tag)] -= 1

    fam_pos, fam_neg = Counter(), Counter()
    for vid_id in history:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for f in {get_parent_tag(t) for t in vid.get('tags', [])}:
                fam_pos[f] += 1
    for vid_id in dislikes:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for f in {get_parent_tag(t) for t in vid.get('tags', [])}:
                fam_neg[f] += 1

    def tag_evidence(raw_tag):
        p = get_parent_tag(raw_tag)
        pos, neg = fam_pos.get(p, 0), fam_neg.get(p, 0)
        if pos and neg:
            return {'tag': raw_tag, 'cls': 'mixed', 'level': 2}
        if pos:
            return {'tag': raw_tag, 'cls': 'pos', 'level': 1 if pos <= 1 else (2 if pos <= 3 else 3)}
        if neg:
            return {'tag': raw_tag, 'cls': 'neg', 'level': 1 if neg <= 1 else (2 if neg <= 3 else 3)}
        return {'tag': raw_tag, 'cls': 'unknown', 'level': 0}

    def score_of(video):
        s, fams = 0, {}
        for tag in video.get('tags', []):
            fams.setdefault(get_parent_tag(tag), []).append(tag)
        for parent in fams:
            s += tw.get(parent, 0)
        return s

    def pack(video, ctype):
        return {'title': video['title'],
                'filename': video['filename'],
                'type': ctype,
                'tags': [tag_evidence(t) for t in video.get('tags', [])]}

    profile_ids = set(history) | set(dislikes)
    exploit_videos, explore_videos = [], []
    for v in VIDEOS:
        if str(v['id']) in profile_ids:
            continue
        sc = score_of(v)
        if sc > 0:
            exploit_videos.append((sc, pack(v, 'exploit')))
        elif sc == 0:
            explore_videos.append(pack(v, 'explore'))
    exploit_videos = [p for _, p in sorted(exploit_videos, key=lambda x: -x[0])][:24]
    random.shuffle(explore_videos)
    explore_videos = explore_videos[:24]

    next_link = url_for('guided_exploit', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_control.html', prev_url=prev_link, next_url=next_link,
                           exploit_videos=exploit_videos,
                           explore_videos=explore_videos)


@app.route('/guided_exploit', methods=['GET'])
def guided_exploit():
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')
    save_progress(user_id, 'guided_exploit', mode)
    history  = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    picked   = request.args.get('video_id')
    vote     = request.args.get('vote')

    # record a Like/Dislike if one came in
    if picked:
        video = next((v for v in VIDEOS if str(v['id']) == picked), None)
        if video:
            if vote == 'like' and picked not in history:
                history.append(picked)
            elif vote == 'dislike' and picked not in dislikes:
                dislikes.append(picked)
            if user_id:
                p = user_file(user_id)
                if os.path.exists(p):
                    with open(p, 'r', encoding='utf-8') as f:
                        ud = json.load(f)
                    ud.setdefault('interaction_log', []).append({
                        'title': video['title'], 'type': vote,
                        'video_path': video['filename'], 'tags': video['tags']
                    })
                    with open(p, 'w', encoding='utf-8') as f:
                        json.dump(ud, f, indent=2)

    try:
        explore = int(request.args.get('explore') or 0)
    except (TypeError, ValueError):
        explore = 0
    tested_high = request.args.get('tested_high') == '1' or explore >= 3
    tested_low  = request.args.get('tested_low')  == '1' or explore <= 0
    prev_link = url_for('guided_control', user_id=user_id, mode=mode, history=history, dislikes=dislikes)

    # ── Seed Mary's Lesson 1 profile so her interaction history and tag
    #    chart always reflect what she liked/disliked back in Lesson 1. ──
    for mid in MARY_LIKE_IDS:
        if mid not in history:
            history.append(mid)
    for mid in MARY_DISLIKE_IDS:
        if mid not in dislikes:
            dislikes.append(mid)

    # ── Mary's per-family tag weights (guided scoring) ──────────────────
    # +1 per like-tag family, -1 per dislike-tag family. 'animal' stays
    # net-positive (+cats -dogs) so cat videos still score correctly.
    tw = Counter()
    for vid_id in history:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for tag in vid.get('tags', []):
                tw[get_parent_tag(tag)] += 1
    for vid_id in dislikes:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for tag in vid.get('tags', []):
                tw[get_parent_tag(tag)] -= 1

    # ── Per-family EVIDENCE (for colouring tags on the cards) ───────────
    # fam_pos[family] = # of liked videos touching that family; fam_neg the
    # same for disliked. A tag is green if only positive evidence, red if only
    # negative, yellow if both (e.g. 'animal' = cats liked + dogs disliked),
    # white if Mary has no information about it at all.
    fam_pos, fam_neg = Counter(), Counter()
    for vid_id in history:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for f in {get_parent_tag(t) for t in vid.get('tags', [])}:
                fam_pos[f] += 1
    for vid_id in dislikes:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for f in {get_parent_tag(t) for t in vid.get('tags', [])}:
                fam_neg[f] += 1

    def tag_evidence(raw_tag):
        p = get_parent_tag(raw_tag)
        pos, neg = fam_pos.get(p, 0), fam_neg.get(p, 0)
        if pos and neg:
            return {'tag': raw_tag, 'cls': 'mixed', 'level': 2}
        if pos:
            return {'tag': raw_tag, 'cls': 'pos', 'level': 1 if pos <= 1 else (2 if pos <= 3 else 3)}
        if neg:
            return {'tag': raw_tag, 'cls': 'neg', 'level': 1 if neg <= 1 else (2 if neg <= 3 else 3)}
        return {'tag': raw_tag, 'cls': 'unknown', 'level': 0}

    def _guided_score(video, tw):
        """Educational scoring: one point per liked-tag family match, deduplicated per family."""
        score = 0
        breakdown = []
        families = {}
        for tag in video.get('tags', []):
            p = get_parent_tag(tag)
            families.setdefault(p, []).append(tag)
        for parent, tags in families.items():
            w = tw.get(parent, 0)
            if w != 0:
                score += w
                breakdown.append({'family': parent, 'points': w, 'found_tags': tags})
        return round(score, 2), breakdown

    def make_card(video, ctype):
        sc, bd = _guided_score(video, tw)
        return {'video': video, 'type': ctype, 'score': sc,
                'breakdown_dict': {'content_details': bd},
                'tags_ev': [tag_evidence(t) for t in video.get('tags', [])]}

    # ── Functional Generate: fresh recommendations for the current slider ──
    # Exploit = high-scoring videos that match what Mary already likes.
    # Explore = videos with a score of 0 (tags Mary has no evidence for).
    # We resample every Generate so students see new videos each time.
    profile_ids = set(history) | set(dislikes)
    scored = []
    for v in VIDEOS:
        if str(v['id']) in profile_ids:
            continue
        sc, _bd = _guided_score(v, tw)
        scored.append((v, sc))
    # Food mission: until Mary has liked food, Exploit must never show a food
    # video -- even one that scores above zero through another tag (e.g. a
    # "funny" sushi video). Food can only arrive through Explore at first.
    food_fam = get_parent_tag('food')
    food_known = tw.get(food_fam, 0) > 0
    def _is_food(v):
        return food_fam in {get_parent_tag(t) for t in v.get('tags', [])}
    exploit_cands = sorted([v for v, sc in scored
                            if sc > 0 and (food_known or not _is_food(v))],
                           key=lambda v: _guided_score(v, tw)[0], reverse=True)
    explore_cands = [v for v, sc in scored if sc == 0]

    n_explore = max(0, min(3, explore))
    n_exploit = 3 - n_explore

    # Food mission (3 likes): after Mary's FIRST food like, food scores +1, so
    # it is no longer a score-0 Explore pick, and it is far below her cat and
    # space videos for Exploit -- food used to vanish and the student was
    # stuck at 1/3. Until she has FOOD_GOAL food likes, food is still a topic
    # the recommender is exploring: one Explore slot always shows a food video
    # she has not rated yet. Once she has FOOD_GOAL likes, food is part of her
    # profile and one Exploit slot shows food, so step 4 ("does food show up
    # on Exploit now?") works.
    FOOD_GOAL = 3
    food_likes_so_far = sum(1 for vid in set(history)
                            if _is_food(next((x for x in VIDEOS if str(x['id']) == vid), {}) or {}))
    unrated_food = [v for v, sc in scored if _is_food(v)]

    # Videos the student has already been shown this session — exclude them so
    # each Generate (and slider move) brings videos they haven't seen yet.
    shown = set(request.args.getlist('shown'))
    exploit_fresh = [v for v in exploit_cands if str(v['id']) not in shown]
    explore_fresh = [v for v in explore_cands if str(v['id']) not in shown]
    # If we've exhausted the unseen videos in a category we still need, start
    # that category over. Only the empty one is reset -- resetting both used to
    # bring back exploit videos the student had already been shown.
    if n_exploit and len(exploit_fresh) < n_exploit:
        exploit_fresh = list(exploit_cands)
        shown -= {str(v['id']) for v in exploit_cands}
    if n_explore and len(explore_fresh) < n_explore:
        explore_fresh = list(explore_cands)
        shown -= {str(v['id']) for v in explore_cands}

    # Draw exploit picks from a wide band of the positive-scoring videos rather
    # than a narrow top slice. With a top-14 cut, a tag family Mary has only
    # just started liking (e.g. food) could never break in -- her long-standing
    # cat and space videos filled every slot -- so the feed also felt repetitive.
    exploit_top = exploit_fresh[:30] or exploit_fresh
    exploit_sel = random.sample(exploit_top, min(n_exploit, len(exploit_top))) if n_exploit else []
    explore_sel = random.sample(explore_fresh, min(n_explore, len(explore_fresh))) if n_explore else []

    def _pick_food(exclude):
        pool = [v for v in unrated_food if str(v['id']) not in shown and v not in exclude] \
               or [v for v in unrated_food if v not in exclude]
        return random.choice(pool) if pool else None

    if 0 < food_likes_so_far < FOOD_GOAL and n_explore and not any(_is_food(v) for v in explore_sel):
        f = _pick_food(exploit_sel + explore_sel)
        if f:
            explore_sel = [f] + explore_sel[:n_explore - 1]
    if food_likes_so_far >= FOOD_GOAL and n_exploit and not any(_is_food(v) for v in exploit_sel):
        f = _pick_food(exploit_sel + explore_sel)
        if f:
            exploit_sel = [f] + exploit_sel[:n_exploit - 1]

    recommendations = [make_card(v, 'exploit') for v in exploit_sel] + \
                      [make_card(v, 'explore') for v in explore_sel]

    # Remember everything shown so far (for the next Generate / slider move).
    shown_ids = sorted(shown | {str(v['id']) for v in exploit_sel + explore_sel})

    # ── Progress gate: Next unlocks once Mary has liked FOOD_GOAL food videos ──
    # (it used to unlock after trying all four slider positions).
    seen = sorted({s for s in request.args.getlist('seen') if s in ('0', '1', '2', '3')})
    food_like_count = sum(
        1 for vid in set(history)
        if 'food' in (next((x for x in VIDEOS if str(x['id']) == vid), {}) or {}).get('tags', []))
    unlocked = food_like_count >= FOOD_GOAL

    # history + green/red tag chart
    likes_tags    = Counter(t for v in VIDEOS if str(v['id']) in history  for t in v.get('tags', []))
    dislikes_tags = Counter(t for v in VIDEOS if str(v['id']) in dislikes for t in v.get('tags', []))
    all_tags = sorted(set(likes_tags) | set(dislikes_tags),
                      key=lambda t: likes_tags.get(t, 0) - dislikes_tags.get(t, 0), reverse=True)
    chart_data = {'labels': all_tags,
                  'likes_data': [likes_tags.get(t, 0) for t in all_tags],
                  'dislikes_data': [-dislikes_tags.get(t, 0) for t in all_tags]}
    # Mary's interaction history: her Lesson 1 videos, then every video the
    # student has rated for her here (it used to stop at Lesson 1, so the
    # food likes never showed up).
    interaction_log = mary_interaction_log(history, dislikes)

    # guided_rate page is kept in the codebase but removed from the flow —
    # rating now happens on this page, so go straight to "Finding the Balance".
    next_url = url_for('guided_balance', user_id=user_id, mode=mode,
                       history=history, dislikes=dislikes)

    # Mary's live profile map for the black panel: recomputed from her current
    # history/dislikes, so it recolours every time the student rates a video.
    mary_zones, mary_animals = _mary_profile_zones(history, dislikes)

    # Food mission: Mary starts with no food videos rated, so 'food' scores 0
    # and can only arrive through Explore. Once she likes one, the family turns
    # positive and food shows up in her feed on its own.
    food_liked = any('food' in (next((x for x in VIDEOS if str(x['id']) == vid), {}) or {}).get('tags', [])
                     for vid in history)
    food_on_screen = any('food' in c['video'].get('tags', []) for c in recommendations)

    return render_template('guided_exploit.html', prev_url=prev_link,
                           mary_zones=mary_zones, mary_animals=mary_animals,
                           food_liked=food_liked, food_on_screen=food_on_screen,
                           food_like_count=food_like_count, food_goal=FOOD_GOAL,
                           recommendations=recommendations,
                           explore=n_explore, n_exploit=n_exploit,
                           history=history, dislikes=dislikes,
                           user_id=user_id, mode=mode,
                           tested_high=tested_high, tested_low=tested_low,
                           chart_data=chart_data, interaction_log=interaction_log,
                           seen=seen, unlocked=unlocked, shown=shown_ids,
                           next_url=next_url)

@app.route('/guided_rate', methods=['GET'])
def guided_rate():
    """Separate rating page: students like/dislike recommendations, watch
    Mary's profile (tag chart) update, and Generate new recs from the updated
    profile. Kept separate from the slider page so students do one thing at a
    time (item 19)."""
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')
    history  = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    picked   = request.args.get('video_id')
    vote     = request.args.get('vote')
    rated_count = 0
    try:
        rated_count = int(request.args.get('rated') or 0)
    except (TypeError, ValueError):
        rated_count = 0

    # Record a like/dislike into Mary's profile so future recs + the tag chart
    # reflect it immediately.
    if picked:
        video = next((v for v in VIDEOS if str(v['id']) == picked), None)
        if video:
            if vote == 'like' and picked not in history:
                history.append(picked); rated_count += 1
            elif vote == 'dislike' and picked not in dislikes:
                dislikes.append(picked); rated_count += 1
            if user_id:
                p = user_file(user_id)
                if os.path.exists(p):
                    with open(p, 'r', encoding='utf-8') as f:
                        ud = json.load(f)
                    ud.setdefault('interaction_log', []).append({
                        'title': video['title'], 'type': vote,
                        'video_path': video['filename'], 'tags': video['tags']})
                    with open(p, 'w', encoding='utf-8') as f:
                        json.dump(ud, f, indent=2)

    # Keep Mary's Lesson 1 profile as the baseline.
    for mid in MARY_LIKE_IDS:
        if mid not in history:
            history.append(mid)
    for mid in MARY_DISLIKE_IDS:
        if mid not in dislikes:
            dislikes.append(mid)

    tw = Counter()
    for vid_id in history:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for tag in vid.get('tags', []):
                tw[get_parent_tag(tag)] += 1
    for vid_id in dislikes:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for tag in vid.get('tags', []):
                tw[get_parent_tag(tag)] -= 1

    fam_pos, fam_neg = Counter(), Counter()
    for vid_id in history:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for f in {get_parent_tag(t) for t in vid.get('tags', [])}:
                fam_pos[f] += 1
    for vid_id in dislikes:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for f in {get_parent_tag(t) for t in vid.get('tags', [])}:
                fam_neg[f] += 1

    def tag_evidence(raw_tag):
        p = get_parent_tag(raw_tag)
        pos, neg = fam_pos.get(p, 0), fam_neg.get(p, 0)
        if pos and neg:
            return {'tag': raw_tag, 'cls': 'mixed', 'level': 2}
        if pos:
            return {'tag': raw_tag, 'cls': 'pos', 'level': 1 if pos <= 1 else (2 if pos <= 3 else 3)}
        if neg:
            return {'tag': raw_tag, 'cls': 'neg', 'level': 1 if neg <= 1 else (2 if neg <= 3 else 3)}
        return {'tag': raw_tag, 'cls': 'unknown', 'level': 0}

    def _guided_score(video, tw):
        score, breakdown, families = 0, [], {}
        for tag in video.get('tags', []):
            families.setdefault(get_parent_tag(tag), []).append(tag)
        for parent, tags in families.items():
            w = tw.get(parent, 0)
            if w != 0:
                score += w
                breakdown.append({'family': parent, 'points': w, 'found_tags': tags})
        return round(score, 2), breakdown

    def make_card(video, ctype):
        sc, bd = _guided_score(video, tw)
        return {'video': video, 'type': ctype, 'score': sc,
                'breakdown_dict': {'content_details': bd},
                'tags_ev': [tag_evidence(t) for t in video.get('tags', [])]}

    # Show 3 fresh recommendations to rate: 2 exploit + 1 explore.
    profile_ids = set(history) | set(dislikes)
    scored = [(v, _guided_score(v, tw)[0]) for v in VIDEOS if str(v['id']) not in profile_ids]
    exploit_cands = sorted([v for v, sc in scored if sc > 0],
                           key=lambda v: _guided_score(v, tw)[0], reverse=True)
    explore_cands = [v for v, sc in scored if sc == 0]
    exploit_sel = random.sample(exploit_cands[:14], min(2, len(exploit_cands[:14]))) if exploit_cands else []
    explore_sel = random.sample(explore_cands, min(1, len(explore_cands))) if explore_cands else []
    recommendations = [make_card(v, 'exploit') for v in exploit_sel] + \
                      [make_card(v, 'explore') for v in explore_sel]

    likes_tags    = Counter(t for v in VIDEOS if str(v['id']) in history  for t in v.get('tags', []))
    dislikes_tags = Counter(t for v in VIDEOS if str(v['id']) in dislikes for t in v.get('tags', []))
    all_tags = sorted(set(likes_tags) | set(dislikes_tags),
                      key=lambda t: likes_tags.get(t, 0) - dislikes_tags.get(t, 0), reverse=True)
    chart_data = {'labels': all_tags,
                  'likes_data': [likes_tags.get(t, 0) for t in all_tags],
                  'dislikes_data': [-dislikes_tags.get(t, 0) for t in all_tags]}

    interaction_log = mary_interaction_log(history, dislikes)

    unlocked = rated_count >= 2
    next_url = url_for('guided_balance', user_id=user_id, mode=mode,
                       history=history, dislikes=dislikes)
    return render_template('guided_rate.html',
                           recommendations=recommendations,
                           history=history, dislikes=dislikes,
                           user_id=user_id, mode=mode,
                           chart_data=chart_data, interaction_log=interaction_log,
                           rated_count=rated_count, unlocked=unlocked,
                           next_url=next_url)

@app.route('/guided_explore', methods=['GET'])
def guided_explore():
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')
    history  = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    return redirect(url_for('guided_exploit', user_id=user_id, mode=mode,
                            history=history, dislikes=dislikes))


@app.route('/guided_balance')
def guided_balance():
    # "Finding the Balance" — recap shown after the Exploit/Explore experiment.
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')
    save_progress(user_id, 'guided_exploit', mode)
    history  = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    prev_link = url_for('guided_exploit', user_id=user_id, mode=mode, history=history, dislikes=dislikes)

    def collect_tags(ids):
        out = []
        for vid_id in ids:
            v = next((x for x in VIDEOS if str(x['id']) == vid_id), None)
            if v:
                for t in v.get('tags', []):
                    if t not in out:
                        out.append(t)
        return out

    # BEFORE = exactly Mary's Lesson 1 profile. Same source of truth the
    # Lesson 1 pages use (MARY_LIKE_IDS), and NOT truncated, so the tags shown
    # here are the same tags the student saw at the end of Lesson 1.
    before_tags = collect_tags(MARY_LIKE_IDS)
    base_dis_tags = collect_tags(MARY_DISLIKE_IDS)

    # AFTER = before + whatever THIS student actually rated during Lesson 2.
    # Anything already in Mary's Lesson 1 profile is dropped, so what's left is
    # genuinely the student's own contribution — nothing hard-coded.
    lesson2_likes    = [i for i in history  if i not in MARY_LIKE_IDS]
    lesson2_dislikes = [i for i in dislikes if i not in MARY_DISLIKE_IDS]

    new_like_tags = [t for t in collect_tags(lesson2_likes)
                     if t not in before_tags]
    # Exclude anything already drawn in the After column so no tag appears twice.
    new_dislike_tags = [t for t in collect_tags(lesson2_dislikes)
                        if t not in base_dis_tags
                        and t not in new_like_tags
                        and t not in before_tags]

    # New tags FIRST so the student sees their own contribution immediately
    # instead of hunting for it at the end of Mary's 16 existing tags.
    after_tags = [{'tag': t, 'is_new': True}  for t in new_like_tags] + \
                 [{'tag': t, 'is_new': False} for t in before_tags]
    has_new = bool(new_like_tags or new_dislike_tags)

    next_link = url_for('guided_quiz2', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_balance.html', prev_url=prev_link, next_url=next_link,
                           before_tags=before_tags, after_tags=after_tags,
                           new_like_tags=new_like_tags,
                           new_dislike_tags=new_dislike_tags, has_new=has_new)

@app.route('/guided_quiz2')
def guided_quiz2():
    # "Think About It!" reflection questions shown before Lesson 2 ends.
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')
    save_progress(user_id, 'guided_exploit', mode)
    history  = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    prev_link = url_for('guided_balance', user_id=user_id, mode=mode, history=history, dislikes=dislikes)
    next_link = url_for('guided_map', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_quiz2.html', prev_url=prev_link, next_url=next_link)


# The 8 Voronoi cells on the map (same positions as the NatureGroup code
# built into each map page). "Animals" is a container that holds the
# Cats + Dogs circles, and "Nature" is a container that holds the Ocean +
# Volcano circles -- Ocean and Volcano are no longer regions of their own.
MAP_ZONES = [
    {'name': 'Space',   'x': 70,  'y': 85},
    {'name': 'Sports',  'x': 260, 'y': 35},
    {'name': 'Animals', 'x': 215, 'y': 235},
    {'name': 'Art',     'x': 45,  'y': 340},
    {'name': 'Food',    'x': 430, 'y': 170},
    {'name': 'Humor',   'x': 120, 'y': 465},
    {'name': 'Dance',   'x': 255, 'y': 455},
    {'name': 'Nature',  'x': 425, 'y': 390},
]

# Sub-regions drawn as circles inside Nature. They keep their own tag
# families in ZONE_FAMILIES, so a video is still filed under Ocean/Volcano;
# it just shows up as a circle in Nature instead of a separate region.
NATURE_SUBS = ['Ocean', 'Volcano']

# Which tag families belong to each named zone. Order matters: a video is
# assigned to the FIRST zone it matches. Zones not listed (Sports, Food,
# Animals) have no families, so they only ever stay "unknown" (white).
ZONE_FAMILIES = [
    ('Cats',    ['cat']),
    ('Dogs',    ['dog']),
    ('Space',   ['space', 'science']),
    ('Ocean',   ['ocean']),
    ('Volcano', ['mountain']),
    ('Art',     ['art']),
    ('Food',    ['food']),
    ('Sports',  ['sport', 'sports']),
    ('Humor',   ['unreal/funny']),
    # Last, so Nature only claims videos no other region wants.
    ('Nature',  ['plant', 'nature']),
]

# The sub-circles drawn INSIDE the Animals region. A video joins a group by
# carrying any of its tags, independently of ZONE_FAMILIES -- so one video can
# colour both its habitat region (e.g. Ocean) and Animals. This is the rule the
# hard-coded 'turtle' circle already used, generalised to four groups.
ANIMAL_GROUPS = [
    ('Cats',           ['cat', 'kitten']),
    ('Dogs',           ['dog', 'puppy']),
    ('Marine Animals', ['turtle', 'shark', 'dolphin', 'whale', 'fish',
                        'sea lion']),
    ('Wildlife',       ['bird', 'birds', 'eagle', 'macaw', 'parrot', 'peacock',
                        'seagull', 'cockatoo', 'flamingo', 'roadrunner',
                        'ostrich', 'bear', 'raccoon', 'meerkat', 'elephant',
                        'giraffe', 'panda', 'sloth', 'lion', 'wildlife',
                        'hamster', 'mouse', 'pig', 'butterfly', 'butterflies',
                        'insects']),
]

def _mary_profile_zones(history, dislikes):
    """Assign each liked/disliked video to a zone and collect that video's tags
    there, so the Lesson 1 map gains extra tags + colors as the student likes
    more in Explore/Exploit. green=like, red=dislike, white=unknown."""
    # Generic tags that describe many zones at once (e.g. a cat, a dog and a
    # turtle are all "animals"). They never define a zone, so we keep them out
    # of the zone tag labels to avoid confusing overlap.
    GENERIC_TAGS = {'animal', 'animals'}

    def _zone_of_video(v):
        raw = set(v.get('tags', []))
        # Dance shares the 'unreal/funny' family with memes etc., so route it by
        # its raw tag before the family lookup.
        if raw & {'dancing', 'dance'}:
            return 'Dance'
        parents = {get_parent_tag(t) for t in v.get('tags', [])}
        for name, fams in ZONE_FAMILIES:
            if parents & set(fams):
                return name
        return None

    like_count    = Counter()
    dislike_count = Counter()
    like_tags     = defaultdict(list)
    dislike_tags  = defaultdict(list)

    def _accumulate(ids, count_store, tag_store):
        for vid_id in ids:
            v = next((x for x in VIDEOS if str(x['id']) == vid_id), None)
            if not v:
                continue
            zone = _zone_of_video(v)
            if not zone:
                continue
            count_store[zone] += 1
            for tag in v.get('tags', []):
                if tag in GENERIC_TAGS:
                    continue
                if tag not in tag_store[zone]:
                    tag_store[zone].append(tag)

    _accumulate(history,  like_count,    like_tags)
    _accumulate(dislikes, dislike_count, dislike_tags)

    # ── Sub-categories ────────────────────────────────────────────────────
    # Every active region gets circles inside it (like Cats/Dogs inside
    # Animals) instead of a bare list of tags. Videos in a zone are grouped by
    # their most specific "topic" tag, and each group becomes one circle.
    ZONE_FAM_MAP = dict(ZONE_FAMILIES)

    # Zones whose videos all share one generic word ('art', 'sport'), so that
    # word makes a single useless circle. For these we skip the generic word
    # and group by the next tag instead -> Paintings / Drawings / Pottery,
    # Football / Soccer / Basketball ... (all read straight from videos.json).
    SPLIT_ZONES = {'Art', 'Sports'}

    def _topic_tag(v, zone):
        """The tag that best names this video's sub-category."""
        cands = [t for t in v.get('tags', []) if t not in GENERIC_TAGS]
        if not cands:
            return None
        fams = set(ZONE_FAM_MAP.get(zone, []))

        if zone in SPLIT_ZONES:
            # first tag that isn't the zone's own generic word
            for t in cands:
                if t not in fams:
                    return t
            return cands[0]

        # Prefer a tag that actually defines the zone (e.g. 'ocean' in Ocean).
        for t in cands:
            if get_parent_tag(t) in fams or t in fams:
                return t
        return cands[0]

    # topic -> {'zone', 'likes', 'dislikes', 'like_tags', 'dislike_tags'}
    subs = {}

    def _accumulate_subs(ids, key):
        for vid_id in ids:
            v = next((x for x in VIDEOS if str(x['id']) == vid_id), None)
            if not v:
                continue
            zone = _zone_of_video(v)
            if not zone:
                continue
            topic = _topic_tag(v, zone)
            if not topic:
                continue
            rec = subs.setdefault(topic, {'zone': zone, 'likes': 0,
                                          'dislikes': 0, 'like_tags': [],
                                          'dislike_tags': []})
            rec[key] += 1
            store = rec['like_tags'] if key == 'likes' else rec['dislike_tags']
            for t in v.get('tags', []):
                if t not in GENERIC_TAGS and t not in store:
                    store.append(t)

    _accumulate_subs(history,  'likes')
    _accumulate_subs(dislikes, 'dislikes')

    def _label_for(topic):
        # 'cat' -> 'Cats', 'beach' -> 'Beaches', 'volcano' -> 'Volcanoes'
        word = topic.replace('_', ' ').title()
        low = word.lower()
        if low.endswith(('s', 'x', 'z', 'ch', 'sh')):
            return word + 'es'
        if low.endswith('o'):
            return word + 'es'
        if low.endswith('y') and not low.endswith(('ay', 'ey', 'iy', 'oy', 'uy')):
            return word[:-1] + 'ies'
        return word + 's'

    def _circle_label(topic, zone):
        # Sport and art sub-topics read better singular ("Soccer", "Painting")
        # than force-pluralised ("Soccers", "Paintings"/"Tennises").
        if zone in SPLIT_ZONES:
            return topic.replace('_', ' ').title()
        return _label_for(topic)

    circles_by_zone = defaultdict(list)
    for topic, rec in subs.items():
        if rec['likes'] and rec['dislikes']:
            st = 'mixed'
            tags = list(rec['like_tags'])
            for t in rec['dislike_tags']:
                if t not in tags:
                    tags.append(t)
        elif rec['likes']:
            st, tags = 'like', rec['like_tags']
        else:
            st, tags = 'dislike', rec['dislike_tags']
        circles_by_zone[rec['zone']].append({
            'label': _circle_label(topic, rec['zone']), 'status': st, 'tags': tags,
        })
    # Biggest group first so the largest circle is drawn behind the others.
    for zname in circles_by_zone:
        circles_by_zone[zname].sort(key=lambda c: -len(c['tags']))

    # ── Tag-family weights: EXACTLY what the recommender scores with ────
    # The recommender adds every tag of a rated video to its family weight,
    # even when the map files that video under one zone (e.g. a volcano video
    # tagged 'art', or a cat video tagged 'painting' both raise 'art').
    # Colouring the zones from these weights keeps the map and the
    # recommendations telling the same story.
    fam_pos, fam_neg = Counter(), Counter()
    fam_tags_pos, fam_tags_neg = defaultdict(list), defaultdict(list)

    def _accumulate_fams(ids, cnt, tag_store):
        for vid_id in ids:
            v = next((x for x in VIDEOS if str(x['id']) == vid_id), None)
            if not v:
                continue
            for tag in v.get('tags', []):
                if tag in GENERIC_TAGS:
                    continue
                fam = get_parent_tag(tag)
                cnt[fam] += 1
                if tag not in tag_store[fam]:
                    tag_store[fam].append(tag)

    _accumulate_fams(history,  fam_pos, fam_tags_pos)
    _accumulate_fams(dislikes, fam_neg, fam_tags_neg)

    def status_and_tags(name):
        fams = ZONE_FAM_MAP.get(name)

        if fams:
            pos = sum(fam_pos.get(f, 0) for f in fams)
            neg = sum(fam_neg.get(f, 0) for f in fams)

            def _tags(from_zone, from_fams):
                # prefer tags of videos actually filed in this zone; otherwise
                # show the family tags that earned the weight
                if from_zone:
                    return from_zone[:6]
                out = []
                for f in fams:
                    for t in from_fams.get(f, []):
                        if t not in out:
                            out.append(t)
                return out[:6]

            if pos > neg:
                return 'like', _tags(like_tags.get(name, []), fam_tags_pos)
            if neg > pos:
                return 'dislike', _tags(dislike_tags.get(name, []), fam_tags_neg)
            if pos and neg:      # equal evidence both ways -> mixed (yellow)
                merged = _tags(like_tags.get(name, []), fam_tags_pos)
                for t in _tags(dislike_tags.get(name, []), fam_tags_neg):
                    if t not in merged:
                        merged.append(t)
                return 'mixed', merged[:6]
            return 'unknown', []

        # Zones without a tag family (Animals, Dance) keep the video-count rule
        likes = like_count.get(name, 0)
        dis   = dislike_count.get(name, 0)
        if likes and dis:
            merged = list(like_tags.get(name, []))
            for t in dislike_tags.get(name, []):
                if t not in merged:
                    merged.append(t)
            return 'mixed', merged
        if likes:
            return 'like', like_tags.get(name, [])
        if dis:
            return 'dislike', dislike_tags.get(name, [])
        return 'unknown', []

    zones = []
    for z in MAP_ZONES:
        st, tags = status_and_tags(z['name'])  # Animals/Sports/Food -> unknown
        zones.append({'name': z['name'], 'x': z['x'], 'y': z['y'],
                      'circles': circles_by_zone.get(z['name'], []),
                      'status': st, 'tags': tags})

    # A specific creature sub-circle (e.g. Turtles) driven by a single tag, so
    # it only appears once the student actually likes/dislikes such a video.
    def status_and_tags_for_tags(tagnames):
        want = set(tagnames)
        lt, dt, lc, dc = [], [], 0, 0
        for vid_id in history:
            v = next((x for x in VIDEOS if str(x['id']) == vid_id), None)
            if v and want & set(v.get('tags', [])):
                lc += 1
                for t in v['tags']:
                    if t not in GENERIC_TAGS and t not in lt:
                        lt.append(t)
        for vid_id in dislikes:
            v = next((x for x in VIDEOS if str(x['id']) == vid_id), None)
            if v and want & set(v.get('tags', [])):
                dc += 1
                for t in v['tags']:
                    if t not in GENERIC_TAGS and t not in dt:
                        dt.append(t)
        if lc and dc:
            merged = list(lt)
            for t in dt:
                if t not in merged:
                    merged.append(t)
            return 'mixed', merged
        if lc:
            return 'like', lt
        if dc:
            return 'dislike', dt
        return 'unknown', []

    def status_and_tags_for_tag(tagname):
        return status_and_tags_for_tags([tagname])

    cats_status, cats_tags = status_and_tags('Cats')
    dogs_status, dogs_tags = status_and_tags('Dogs')
    turtles_status, turtles_tags = status_and_tags_for_tag('turtle')
    # Cats and Dogs are both animals, so surface the shared "animal" tag on
    # each (the generic tag is normally hidden, but here it's pedagogically
    # useful to show what Cats and Dogs have in common).
    def _with_animal(tags):
        return [t for t in tags if t != 'animal'] + ['animal']
    animals = {
        'cats': {'status': cats_status, 'tags': _with_animal(cats_tags or ['cat'])},
        'dogs': {'status': dogs_status, 'tags': _with_animal(dogs_tags or ['dog'])},
        'turtles': {'status': turtles_status, 'tags': turtles_tags or ['turtle']},
        # Space sub-circles, driven by real tags rather than a hard-coded list.
        'rockets': dict(zip(('status', 'tags'), status_and_tags_for_tag('rocket'))),
        'nebula':  dict(zip(('status', 'tags'), status_and_tags_for_tag('nebula'))),
    }

    # The circles inside the Animals region. Cats and Dogs keep the exact
    # status/tags they have always had, so Lesson 1 looks unchanged; Marine
    # Animals and Wildlife appear only once the student has rated one, the same
    # way the Turtles circle used to.
    animal_circles = [
        {'label': 'Cats', 'status': cats_status,
         'tags': _with_animal(cats_tags or ['cat'])},
        {'label': 'Dogs', 'status': dogs_status,
         'tags': _with_animal(dogs_tags or ['dog'])},
    ]
    for _gname, _gtags in ANIMAL_GROUPS:
        if _gname in ('Cats', 'Dogs'):
            continue
        _gst, _gtg = status_and_tags_for_tags(_gtags)
        if _gst == 'unknown':
            continue
        animal_circles.append({'label': _gname, 'status': _gst,
                               'tags': _gtg[:6]})
    for z in zones:
        if z['name'] == 'Animals':
            z['circles'] = animal_circles

    # Nature is a container too: Ocean and Volcano sit inside it as circles,
    # sent even when unrated; each page decides whether to draw an unrated one. Any of Nature's own topic circles (plants...) follow.
    nature_circles = []
    for _sub in NATURE_SUBS:
        _sst, _stg = status_and_tags(_sub)
        nature_circles.append({'label': _sub, 'status': _sst, 'tags': _stg[:6]})
        animals[_sub.lower()] = {'status': _sst, 'tags': _stg[:6]}
    for z in zones:
        if z['name'] == 'Nature':
            z['circles'] = nature_circles + z.get('circles', [])

    # "Animals" holds no videos itself, so its colour is derived from the
    # circles inside it: one liked + one disliked => mixed => light yellow,
    # exactly like the Lesson 1 map.
    def _combine(*statuses):
        seen = {s for s in statuses if s != 'unknown'}
        if not seen:
            return 'unknown'
        if len(seen) > 1:
            return 'mixed'
        return seen.pop()

    for z in zones:
        if z['name'] == 'Animals':
            z['status'] = _combine(*[c['status'] for c in animal_circles])
        else:
            # Same rule as Animals: if the circles inside a region disagree
            # (e.g. Painting liked but Abstract disliked), the region is mixed
            # -> light yellow, instead of showing green over a red circle.
            inner = [c['status'] for c in z.get('circles', [])]
            if inner:
                combined = _combine(*inner)
                if combined != 'unknown':
                    z['status'] = combined
    return zones, animals


def _character_profile_zones(profile, top_n=6, dislike_tags=None):
    """Build a topic map for one of the sidebar characters.

    Their taste is stored as {tag: weight}, but the map wants video ids, so we
    score every video against that profile and treat the best-matching ones as
    the videos they liked. Those ids go through _mary_profile_zones, so a
    character's map obeys exactly the same colour / tag / sub-circle rules as
    every map in the guided lessons.
    """
    def _score(v):
        total = 0
        for t in v.get('tags', []):
            total += profile.get(t, 0)
            parent = get_parent_tag(t)
            if parent != t:
                total += profile.get(parent, 0)
        return total

    scored = [(v, _score(v)) for v in VIDEOS]
    scored = [(v, s) for v, s in scored if s > 0]
    # Highest match first; video id breaks ties so the map never shuffles.
    scored.sort(key=lambda vs: (-vs[1], vs[0]['id']))
    liked_ids = [str(v['id']) for v, _s in scored[:top_n]]

    # A couple of disliked videos too, so a character's map shows a red region
    # as well as green ones. Anything already picked as a like is skipped.
    disliked_ids = []
    for t in (dislike_tags or []):
        want = get_parent_tag(t)
        cands = []
        for v in VIDEOS:
            if str(v['id']) in liked_ids:
                continue
            fams = {get_parent_tag(x) for x in v.get('tags', [])}
            if want not in fams and t not in v.get('tags', []):
                continue
            # Only families that actually colour a region matter here. Rank by
            # how many OTHER regions the video would tint, so disliking it
            # marks the intended region and leaves the rest alone. 'dancing'
            # is checked separately because Dance is routed by raw tag.
            zone_fams = {f for _n, fs in ZONE_FAMILIES for f in fs}
            spill = len((fams & zone_fams) - {want})
            if {'dancing', 'dance'} & set(v.get('tags', [])):
                spill += 1
            cands.append((spill, v['id'], str(v['id'])))
        cands.sort()
        disliked_ids += [c[2] for c in cands[:2]]
    return _mary_profile_zones(liked_ids, disliked_ids)

@app.route('/guided_map')
def guided_map():
    # "Mary's Profile's Map" — colored from her current likes/dislikes so the
    # student sees how their new likes (e.g. the turtle) updated the map.
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')
    save_progress(user_id, 'guided_exploit', mode)
    history  = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    prev_link = url_for('guided_quiz2', user_id=user_id, mode=mode, history=history, dislikes=dislikes)

    # Make sure Mary's Lesson 1 profile is always part of the map.
    for mid in MARY_LIKE_IDS:
        if mid not in history:
            history.append(mid)
    for mid in MARY_DISLIKE_IDS:
        if mid not in dislikes:
            dislikes.append(mid)

    # "Before" = Mary's Lesson 1 profile only; "After" = with the new likes/
    # dislikes the student made during Explore/Exploit. Shown side by side.
    zones_before, animals_before = _mary_profile_zones(list(MARY_LIKE_IDS),
                                                       list(MARY_DISLIKE_IDS))
    zones_after,  animals_after  = _mary_profile_zones(history, dislikes)
    next_link = url_for('guided_lesson2_end', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_map.html', prev_url=prev_link,
                           zones_before=zones_before, animals_before=animals_before,
                           zones_after=zones_after, animals_after=animals_after,
                           next_url=next_link)

@app.route('/guided_lesson2_end')
def guided_lesson2_end():
    # "Lesson 2 Complete!" — start Lesson 3 or save & log out.
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_exploit', mode)
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    mark_lesson_done(user_id, 2, history, dislikes)   # Lesson 2 finished
    next_link = url_for('guided_lesson3_intro', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_lesson2_end.html', next_url=next_link)

@app.route('/guided_lesson3_intro')
def guided_lesson3_intro():
    # Lesson 3 opener: two ways the recommender can discover new videos for
    # Mary — using her own profile/scores, or learning from similar people.
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_exploit', mode)
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    mark_lesson_done(user_id, 2, history, dislikes)   # Lesson 2 finished (entering Lesson 3)
    # Lesson 3 teaches collaborative vs content-based filtering, so it starts
    # from Mary's clean Lesson 1 profile -- the student's Lesson 2 experiment
    # ratings are recorded above but NOT carried into Lesson 3.
    history  = list(MARY_LIKE_IDS)
    dislikes = list(MARY_DISLIKE_IDS)
    next_link = url_for('guided_lesson3_qz1', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    prev_link = url_for('guided_lesson2_end', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_lesson3_intro.html', next_url=next_link,
                           prev_url=prev_link)

@app.route('/guided_lesson3_qz1')
def guided_lesson3_qz1():
    # Lesson 3 reflection quiz (content-based filtering limits), 2 questions.
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_collab', mode)
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    next_link = url_for('guided_content_filtering', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    prev_link = url_for('guided_lesson3_intro', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_lesson3_qz1.html', next_url=next_link,
                           prev_url=prev_link)

@app.route('/guided_content_filtering')
def guided_content_filtering():
    # Lesson 3: worked example of content-based filtering (profile -> video ->
    # score) using the Cat Playing Piano video.
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_exploit', mode)
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')

    # Mary's Lesson 1 profile plus anything the student rated in Lesson 2, so
    # the worked example uses her REAL tags instead of a hard-coded handful.
    for mid in MARY_LIKE_IDS:
        if mid not in history:
            history.append(mid)
    for mid in MARY_DISLIKE_IDS:
        if mid not in dislikes:
            dislikes.append(mid)

    def _tags_of(ids):
        out = []
        for vid_id in ids:
            v = next((x for x in VIDEOS if str(x['id']) == vid_id), None)
            if v:
                for t in v.get('tags', []):
                    if t not in out:
                        out.append(t)
        return out

    like_tags    = _tags_of(history)
    dislike_tags = [t for t in _tags_of(dislikes) if t not in like_tags]

    # The video used in the worked example.
    demo = next((v for v in VIDEOS
                 if 'Cat_Playing_Piano' in v.get('filename', '')), None)
    demo_tags, matched, clashed = [], [], []
    for t in (demo.get('tags', []) if demo else []):
        if t in like_tags:
            cls = 'like'
            matched.append(t)
        elif t in dislike_tags:
            cls = 'dislike'
            clashed.append(t)
        else:
            cls = 'unknown'
        demo_tags.append({'tag': t, 'cls': cls})

    # Tags the new video introduces that Mary has no evidence for yet.
    unknown_tags = [d['tag'] for d in demo_tags if d['cls'] == 'unknown']

    # Mary's full profile is ~20 tags, which buries the point of this page.
    # Show only the tags this video actually touches, plus a count of the rest.
    demo_tag_set = {d['tag'] for d in demo_tags}
    shown_like_tags    = [t for t in like_tags if t in demo_tag_set]
    shown_dislike_tags = [t for t in dislike_tags if t in demo_tag_set]
    more_like    = len(like_tags) - len(shown_like_tags)
    more_dislike = len(dislike_tags) - len(shown_dislike_tags)
    # Keep a couple of unrelated dislikes visible so the row is never empty.
    if not shown_dislike_tags:
        shown_dislike_tags = dislike_tags[:2]
        more_dislike = len(dislike_tags) - len(shown_dislike_tags)

    if matched and not clashed:
        score_label = 'High'
    elif matched:
        score_label = 'Medium'
    else:
        score_label = 'Low'

    next_link = url_for('guided_intro_7', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    prev_link = url_for('guided_lesson3_qz1', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_content_filtering.html', next_url=next_link,
                           prev_url=prev_link,
                           like_tags=shown_like_tags,
                           dislike_tags=shown_dislike_tags,
                           more_like=more_like, more_dislike=more_dislike,
                           unknown_tags=unknown_tags, demo_tags=demo_tags,
                           matched=matched, clashed=clashed,
                           demo_title=(demo or {}).get('title', 'Cat Playing Piano'),
                           score_label=score_label)

@app.route('/guided_7')
def guided_intro_7():
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_exploit', mode)
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    next_link = url_for('guided_collab_slider', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    prev_link = url_for('guided_content_filtering', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_intro_7.html', next_url=next_link,
                           prev_url=prev_link)


@app.route('/guided_collab_slider')
def guided_collab_slider():
    """Lesson 3 training mission — the same shape as guided_control, but the
    axis is Content-Based vs Collaborative. Students preview the mix with the
    slider, then Recommend once to reveal a fresh set. Rating is disabled here;
    the real rating happens on guided_collab."""
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_collab_slider', mode)
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')

    # Mary's Lesson 1 profile is the baseline, so the tag colours match the
    # rest of the lesson and Content-Based has something to score against.
    for mid in MARY_LIKE_IDS:
        if mid not in history:
            history.append(mid)
    for mid in MARY_DISLIKE_IDS:
        if mid not in dislikes:
            dislikes.append(mid)

    lesson3_votes(user_id, history, dislikes)

    fam_pos, fam_neg = Counter(), Counter()
    for vid_id in history:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for f in {get_parent_tag(t) for t in vid.get('tags', [])}:
                fam_pos[f] += 1
    for vid_id in dislikes:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for f in {get_parent_tag(t) for t in vid.get('tags', [])}:
                fam_neg[f] += 1

    def tag_evidence(raw_tag):
        _p = get_parent_tag(raw_tag)
        pos, neg = fam_pos.get(_p, 0), fam_neg.get(_p, 0)
        if pos and neg:
            return {'tag': raw_tag, 'cls': 'mixed', 'level': 2}
        if pos:
            return {'tag': raw_tag, 'cls': 'pos', 'level': 1 if pos <= 1 else (2 if pos <= 3 else 3)}
        if neg:
            return {'tag': raw_tag, 'cls': 'neg', 'level': 1 if neg <= 1 else (2 if neg <= 3 else 3)}
        return {'tag': raw_tag, 'cls': 'unknown', 'level': 0}

    def pack(video, ctype, names=None):
        return {'title': video['title'],
                'filename': video['filename'],
                'type': ctype,
                'who': names or [],
                'tags': [tag_evidence(t) for t in video.get('tags', [])]}

    # Two PURE pools, same settings guided_collab uses, so both Lesson 3 pages
    # agree about which videos are content picks and which are crowd picks.
    content_pool = recommend_batch(history, dislikes, current_user_id=user_id, k=24,
                                   epsilon=0, hybrid_mix=0, demo_only=True, dislike_penalty=1,
                                   neighbors=LESSON3_NEIGHBORS)
    collab_pool  = recommend_batch(history, dislikes, current_user_id=user_id, k=24,
                                   epsilon=0, hybrid_mix=100, demo_only=True, dislike_penalty=1,
                                   neighbors=LESSON3_NEIGHBORS)

    collab_picks = prefer_new_interests([pk for pk in collab_pool if pk.get('is_collab')],
                                        lambda pk: pk['video'], need=3, history=history)
    collab_videos = [pack(pk['video'], 'collab', pk.get('neighbor_names'))
                     for pk in collab_picks][:24]
    _taken = {c['title'] for c in collab_videos}
    content_videos = [pack(pk['video'], 'content')
                      for pk in content_about_mary(
                          [pk for pk in content_pool
                           if not pk.get('is_collab') and pk['video']['title'] not in _taken],
                          lambda pk: pk['video'], history=history, need=3)][:24]

    next_link = url_for('guided_collab', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    prev_link = url_for('guided_intro_7', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_collab_slider.html',
                           next_url=next_link, prev_url=prev_link,
                           content_videos=content_videos,
                           collab_videos=collab_videos)


@app.route('/guided_collab', methods=['GET'])
def guided_collab():
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')
    save_progress(user_id, 'guided_collab', mode)
    history  = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    # First visit starts at 1 Collab + 2 Content (mix 33): this page
    # introduces Collaborative, so one purple card is on screen from the start.
    try:
        mix = int(request.args.get('mix') or 33)   # 0 = Content-Based, 100 = Collaborative
    except (TypeError, ValueError):
        mix = 33
    picked   = request.args.get('video_id')
    vote     = request.args.get('vote')
    # Videos already shown on this page. "Recommend New Videos" (and Like /
    # Dislike) send them back, so the next set skips them. Moving the slider
    # does not, so each slider position starts from its best matches.
    shown    = request.args.getlist('shown')

    if picked:
        video = next((v for v in VIDEOS if str(v['id']) == picked), None)
        if video:
            if vote == 'like' and picked not in history:
                history.append(picked)
            elif vote == 'dislike' and picked not in dislikes:
                dislikes.append(picked)
            if user_id:
                p = user_file(user_id)
                if os.path.exists(p):
                    with open(p, 'r', encoding='utf-8') as f:
                        ud = json.load(f)
                    ud.setdefault('interaction_log', []).append({
                        'title': video['title'], 'type': vote,
                        'video_path': video['filename'], 'tags': video['tags']
                    })
                    with open(p, 'w', encoding='utf-8') as f:
                        json.dump(ud, f, indent=2)

    # Seed Mary's Lesson 1 profile. Without this, content-based scoring has
    # nothing to work from and the Content-Based end of the slider returns
    # essentially random videos instead of ones matching her likes.
    for mid in MARY_LIKE_IDS:
        if mid not in history:
            history.append(mid)
    for mid in MARY_DISLIKE_IDS:
        if mid not in dislikes:
            dislikes.append(mid)

    lesson3_votes(user_id, history, dislikes,
                  add_like=picked if (picked and vote == 'like') else None,
                  add_dislike=picked if (picked and vote == 'dislike') else None)

    tested_content = request.args.get('tested_content') == '1' or mix <= 30
    tested_collab  = request.args.get('tested_collab')  == '1' or mix >= 70

    # Count-based mixing (like the Lesson 2 explore/exploit page): the slider
    # position decides exactly HOW MANY of the 3 cards are Collaborative picks
    # and how many are Content-Based picks, instead of all-or-nothing.
    #   mix 0 -> 0 collab, 33 -> 1, 66 -> 2, 100 -> 3  (same mapping as the ticks)
    n_collab = 3 if mix >= 70 else (2 if mix >= 50 else (1 if mix >= 30 else 0))

    # Two PURE pools (epsilon=0 -> best matches; demo_only=True -> Leo/Ava as neighbors;
    # dislike_penalty=1 keeps the generic 'animal' tag net-positive for Content-Based).
    # k=40 (was 6) so there are enough ranked videos left after skipping the
    # ones already shown. Both pools come back best score first.
    content_pool = recommend_batch(history, dislikes, current_user_id=user_id, k=40,
                                   epsilon=0, hybrid_mix=0, demo_only=True, dislike_penalty=1,
                                   neighbors=LESSON3_NEIGHBORS)
    collab_pool  = recommend_batch(history, dislikes, current_user_id=user_id, k=40,
                                   epsilon=0, hybrid_mix=100, demo_only=True, dislike_penalty=1,
                                   neighbors=LESSON3_NEIGHBORS)

    def _fresh(cands, n, keep_first=None):
        # Best-scoring candidates not shown yet; if they run out, the
        # already-shown ones follow (best first) so there are always n cards.
        # keep_first: candidates that must come before all others even when
        # already shown (Collaborative: new topics before Mary's own ones).
        def order(group):
            new = [p for p in group if str(p['video']['id']) not in shown]
            return new + [p for p in group if p not in new]
        if keep_first is None:
            return order(cands)[:n]
        first = [p for p in cands if keep_first(p)]
        return (order(first) + order([p for p in cands if not keep_first(p)]))[:n]

    # Simple score for learners: every similar person (Leo, Ava...) who liked
    # the video adds how many videos of its topic they liked (at least 3 to
    # count), e.g. Leo 5 ocean + Ava 3 ocean = 8.
    # Ties go to the video Mary's own tags predict least, so real "new
    # discoveries" (like ocean videos) come first.
    collab_cands = prefer_new_interests([p for p in collab_pool if p.get('is_collab')],
                                        lambda p: p['video'], need=3, history=history)
    _topic_counts = demo_topic_counts()
    for p in collab_cands:
        people = list(p.get('neighbor_names') or [])
        score, rows = collab_topic_score(p['video'], people, _topic_counts)
        p['score'] = score
        # only the people whose liking counted are named on the card
        p['neighbor_names'] = [r['name'] for r in rows] or people
        p['breakdown_dict'] = {'people': rows,
                               'content_score': (p.get('breakdown_dict') or {}).get('content_score', 0)}
    # Topics Mary has started to like (1 or 2 likes, not yet the 3 that make
    # it her interest) come first, so after her first ocean like the
    # algorithm keeps checking ocean until it is sure.
    _mary_new = Counter()
    for vid_id in history:
        if str(vid_id) in MARY_LIKE_IDS:
            continue
        _v = next((x for x in VIDEOS if str(x['id']) == str(vid_id)), None)
        if _v:
            for t in {get_parent_tag(x) for x in _v.get('tags', [])} - GENERIC_TOPICS:
                _mary_new[t] += 1
    def _in_progress(video):
        return any(0 < _mary_new.get(get_parent_tag(t), 0) < TOPIC_MIN_LIKES
                   for t in video.get('tags', []))
    # Collaborative is for EXPLORING: videos similar people liked in topics
    # Mary does not like yet come first (topics she has started come first of
    # all). Videos in her current interests (cats, space, and ocean once she
    # has liked 3) only fill a slot if no new-topic video is left.
    _fams_now = mary_interest_families(history)
    def _is_new_topic(video):
        return not ({get_parent_tag(t) for t in video.get('tags', [])} & _fams_now)
    collab_cands.sort(key=lambda p: (not _is_new_topic(p['video']),
                                     not _in_progress(p['video']), -p['score'],
                                     p['breakdown_dict']['content_score']))
    collab_picks = _fresh(collab_cands, n_collab,
                          keep_first=lambda p: _is_new_topic(p['video']))
    _taken = {str(p['video']['id']) for p in collab_picks}
    content_picks = _fresh(content_about_mary(
                               [p for p in content_pool
                                if not p.get('is_collab') and str(p['video']['id']) not in _taken],
                               lambda p: p['video'], history=history, need=3),
                           3 - n_collab)
    # Collaborative first, then Content-Based - same left-to-right order as the
    # slider above (Collaborative on the left, Content-Based on the right).
    picks = collab_picks + content_picks

    # top-up in the unlikely case a pool ran short, so there are always 3 cards
    if len(picks) < 3:
        _have = {str(p['video']['id']) for p in picks}
        for p in content_pool + collab_pool:
            if len(picks) >= 3:
                break
            if str(p['video']['id']) not in _have:
                picks.append(p)
                _have.add(str(p['video']['id']))

    # Per-tag evidence for colouring the recommendation tags (green=liked,
    # red=disliked, yellow=mixed, white=unknown) — same code as Lesson 2.
    _fam_pos, _fam_neg = Counter(), Counter()
    for vid_id in history:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for f in {get_parent_tag(t) for t in vid.get('tags', [])}:
                _fam_pos[f] += 1
    for vid_id in dislikes:
        vid = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if vid:
            for f in {get_parent_tag(t) for t in vid.get('tags', [])}:
                _fam_neg[f] += 1
    def _tag_evidence(raw_tag):
        p = get_parent_tag(raw_tag)
        pos, neg = _fam_pos.get(p, 0), _fam_neg.get(p, 0)
        if pos and neg:
            return {'tag': raw_tag, 'cls': 'mixed', 'level': 2}
        if pos:
            return {'tag': raw_tag, 'cls': 'pos', 'level': 1 if pos <= 1 else (2 if pos <= 3 else 3)}
        if neg:
            return {'tag': raw_tag, 'cls': 'neg', 'level': 1 if neg <= 1 else (2 if neg <= 3 else 3)}
        return {'tag': raw_tag, 'cls': 'unknown', 'level': 0}
    for _pk in picks:
        if isinstance(_pk, dict) and _pk.get('video'):
            _pk['tags_ev'] = [_tag_evidence(t) for t in _pk['video'].get('tags', [])]

    # Remember this set too, for the next "Recommend New Videos" click.
    shown_next = list(shown)
    for _pk in picks:
        _vid = str(_pk['video']['id'])
        if _vid not in shown_next:
            shown_next.append(_vid)

    likes_tags    = Counter(t for v in VIDEOS if str(v['id']) in history  for t in v.get('tags', []))
    dislikes_tags = Counter(t for v in VIDEOS if str(v['id']) in dislikes for t in v.get('tags', []))
    characters = compute_characters(likes_tags)

    all_tags = sorted(set(likes_tags) | set(dislikes_tags),
                      key=lambda t: likes_tags.get(t, 0) - dislikes_tags.get(t, 0), reverse=True)
    chart_data = {'labels': all_tags,
                  'likes_data': [likes_tags.get(t, 0) for t in all_tags],
                  'dislikes_data': [-dislikes_tags.get(t, 0) for t in all_tags]}
    interaction_log = mary_interaction_log(history, dislikes)

    next_url = url_for('guided_intro_8', user_id=user_id, mode=mode,
                       history=history, dislikes=dislikes)

    prev_url = url_for('guided_collab_slider', user_id=user_id, mode=mode,
                       history=history, dislikes=dislikes)

    # ── Ocean mission ────────────────────────────────────────────────
    # Mary has never rated an ocean video, so Content-Based can never reach
    # one. Leo and Ava both love the ocean, so Collaborative can. Tracking it
    # by sea-creature tags rather than the bare 'ocean' tag, because a couple
    # of space videos carry 'ocean'/'wave' incidentally and would give a false
    # hit (e.g. "Astronaut Walking Near Massive Wave").
    SEA_TAGS = {'dolphin', 'turtle', 'fish', 'coral', 'underwater', 'sea'}

    def _is_sea(v):
        return bool(SEA_TAGS & set(v.get('tags', [])))

    ocean_on_screen = any(_is_sea(pk['video']) for pk in picks)
    # Like the food cards in Lesson 2: Collaborative ocean cards flash (card
    # and Like button) until Mary has liked 3 ocean videos.
    ocean_like_count = _mary_new.get('ocean', 0)
    for pk in picks:
        _ocean = any(get_parent_tag(t) == 'ocean' for t in pk['video'].get('tags', []))
        pk['ocean_target'] = bool(pk.get('is_collab') and _ocean
                                  and ocean_like_count < TOPIC_MIN_LIKES)

    # Mary's LIVE profile map for the sidebar: recomputed from her current
    # history/dislikes, so it updates every time the student likes or dislikes.
    mary_zones, mary_animals = _mary_profile_zones(history, dislikes)

    # The mission is finished when Mary's Ocean circle turns green, i.e. her
    # map now matches Leo's and Ava's. Reading it from the map itself means the
    # message can never disagree with what the student is looking at.
    # Ocean is now a circle inside Nature, reported in mary_animals['ocean'].
    ocean_green = (mary_animals.get('ocean') or {}).get('status') == 'like'

    return render_template('guided_collab.html', picks=picks, mix=mix, shown=shown_next,
                           ocean_on_screen=ocean_on_screen, ocean_green=ocean_green,
                           history=history, dislikes=dislikes, user_id=user_id, mode=mode,
                           tested_content=tested_content, tested_collab=tested_collab,
                           voted=bool(picked and vote in ('like', 'dislike')),
                           ocean_like_count=ocean_like_count, ocean_goal=TOPIC_MIN_LIKES,
                           chart_data=chart_data, interaction_log=interaction_log,
                        characters=characters,
                           mary_zones=mary_zones, mary_animals=mary_animals,
                           next_url=next_url, prev_url=prev_url)



@app.route('/guided_8')
def guided_intro_8():
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_collab', mode)
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    next_link = url_for('guided_lesson3_end', user_id=user_id, mode=mode,
                       history=history, dislikes=dislikes)
    prev_link = url_for('guided_collab', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)

    # Mary's FINAL profile map for the recap: her Lesson 1 profile plus every
    # like/dislike the student made during Lesson 3, coloured like every other
    # map in the app.
    map_history, map_dislikes = list(history), list(dislikes)
    for mid in MARY_LIKE_IDS:
        if mid not in map_history:
            map_history.append(mid)
    for mid in MARY_DISLIKE_IDS:
        if mid not in map_dislikes:
            map_dislikes.append(mid)
    mary_zones, mary_animals = _mary_profile_zones(map_history, map_dislikes)

    return render_template('guided_intro_8.html', next_url=next_link,
                           prev_url=prev_link,
                           mary_zones=mary_zones, mary_animals=mary_animals)

@app.route('/guided_lesson3_end')
def guided_lesson3_end():
    # Final Lesson 3 question (collaborative filtering / popularity), then the
    # course-completion screen.
    mode = request.args.get('mode', 'beginner')
    user_id = request.args.get('user_id')
    save_progress(user_id, 'guided_collab', mode)
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    next_link = url_for('guided_lesson3_done', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    prev_link = url_for('guided_intro_8', user_id=user_id, mode=mode,
                        history=history, dislikes=dislikes)
    return render_template('guided_lesson3_end.html', next_url=next_link,
                           prev_url=prev_link)




LESSON_NAMES = {1: 'Introduction to Recommender Systems', 2: 'Exploit vs Explore',
                3: 'Collaborative Filtering'}


@app.route('/lesson_materials/<int:lesson_num>')
def lesson_materials(lesson_num):
    """Teacher materials for one lesson (Lesson Plan, Pre-Assessment, Student
    Worksheet, Post-Assessment, Rubric), shown inside the app. Opened from the "Lesson materials" button
    on the Table of Contents."""
    if lesson_num not in LESSON_NAMES:
        return redirect(url_for('guided_dashboard',
                                user_id=request.args.get('user_id'),
                                mode=request.args.get('mode', 'beginner')))
    user_id = request.args.get('user_id')
    mode = request.args.get('mode', 'beginner')
    section = request.args.get('section', 'plan')
    if section not in ('plan', 'pre', 'worksheet', 'post', 'rubric'):
        section = 'plan'
    return render_template('lesson_materials.html',
        lesson_num=lesson_num,
        lesson_name=LESSON_NAMES[lesson_num],
        section=section,
        slides_url=(LESSON_MATERIALS.get(lesson_num) or {}).get('slides'),
        toc_url=url_for('guided_dashboard', user_id=user_id, mode=mode),
        start_url=url_for(LESSON_START[lesson_num], user_id=user_id, mode=mode),
    )


@app.route('/guided_dashboard')
def guided_dashboard():
    # Table of Contents. Every lesson is open. Which lessons are finished is
    # worked out in the browser from the pages finished with Next
    # (static/progress.js); nothing is stored on the server.
    mode = request.args.get('mode', 'beginner')
    lesson_urls = {
        1: url_for('guided_exploration', mode=mode),
        2: url_for('guided_intro_6', mode=mode),
        3: url_for('guided_lesson3_intro', mode=mode),
    }
    return render_template('guided_dashboard.html',
        user_id=None,
        mode=mode,
        lesson_urls=lesson_urls,
        lesson_pages=LESSON_PAGES,
        lesson_materials=LESSON_MATERIALS,
    )

@app.route('/guided_lesson3_done')
def guided_lesson3_done():
    return guided_lesson_complete(3)


@app.route('/guided_lesson_complete/<int:lesson_num>')
def guided_lesson_complete(lesson_num):
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')
    history  = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')

    # Mark lesson complete and save Mary's profile state
    if user_id:
        p = user_file(user_id)
        if os.path.exists(p):
            with open(p, 'r', encoding='utf-8') as f:
                ud = json.load(f)
            done = ud.get('completed_lessons', [])
            if lesson_num not in done:
                done.append(lesson_num)
            ud['completed_lessons'] = done
            ud['last_lesson_num']   = lesson_num
            if history:
                ud['mary_history']  = history
            if dislikes:
                ud['mary_dislikes'] = dislikes
            with open(p, 'w', encoding='utf-8') as f:
                json.dump(ud, f, indent=2)

    lesson_names = {1:'Introduction to Recommender Systems', 2:'Exploit vs Explore',
                    3:'Collaborative Filtering'}
    lesson_name  = lesson_names.get(lesson_num, '')
    takeaway     = LESSON_TAKEAWAYS.get(lesson_num, '')

    # Next lesson URL (None if this was the last)
    next_lesson_url = None
    if lesson_num < 3:
        next_ep = LESSON_START.get(lesson_num + 1)
        if next_ep:
            next_lesson_url = url_for(next_ep, user_id=user_id, mode=mode,
                                      history=history, dislikes=dislikes)

    dashboard_url = url_for('guided_dashboard', user_id=user_id, mode=mode)

    # After the last lesson the Continue button goes to the course recap (the
    # two sliders side by side) instead of straight back to the dashboard.
    extra = {}
    if lesson_num >= 3:
        next_lesson_url = url_for('guided_course_summary', user_id=user_id,
                                  mode=mode, history=history, dislikes=dislikes)
        extra = {
            'tag_label': 'All 3 Lessons Complete',
            'page_title': 'Course Complete!',
            'continue_label': 'See Your Recap',
        }

    if lesson_num == 3:
        return render_template('guided_lesson3_complete.html',
                               next_url=next_lesson_url)

    template = 'guided_lesson1_complete.html' if lesson_num == 1 else 'guided_lesson_complete.html'
    return render_template(template,
        lesson_num=lesson_num,
        lesson_name=lesson_name,
        takeaway=takeaway,
        next_lesson_url=next_lesson_url,
        dashboard_url=dashboard_url,
        **extra,
    )


@app.route('/guided_course_summary')
def guided_course_summary():
    # End-of-course recap: how Exploit/Explore and Content/Collaborative work
    # and how the two sliders combine to build the three cards in the feed.
    user_id  = request.args.get('user_id')
    mode     = request.args.get('mode', 'beginner')

    feed_url = None
    if user_id:
        # Exploration starts from a blank profile: Mary's likes are not
        # the student's, so they are not passed on.
        feed_url = url_for('explore_page', page=1, user_id=user_id, mode='advanced')

    return render_template('guided_course_summary.html',
        dashboard_url=url_for('guided_dashboard', user_id=user_id, mode=mode),
        feed_url=feed_url,
    )

@app.route('/guided_continue')
def guided_continue():
    user_id          = request.args.get('user_id')
    mode             = request.args.get('mode', 'beginner')
    last_lesson_num  = int(request.args.get('lesson_num', 1))
    last_lesson_name = request.args.get('lesson_name', 'The Video Universe')
    start_ep         = LESSON_START.get(last_lesson_num, 'guided_intro0')
    continue_url     = url_for(start_ep, user_id=user_id, mode=mode)
    # Prefer the exact page they left off on.
    if user_id:
        _p = user_file(user_id)
        if os.path.exists(_p):
            with open(_p, 'r', encoding='utf-8') as f:
                _ud = json.load(f)
            _page = _ud.get('last_page')
            if _page and _ud.get('last_page_lesson') not in _ud.get('completed_lessons', []):
                try:
                    continue_url = url_for(_page, user_id=user_id, mode=mode,
                                           history=_ud.get('last_history', []),
                                           dislikes=_ud.get('last_dislikes', []))
                except Exception:
                    pass
    restart_url      = url_for('guided_exploration', user_id=user_id, mode=mode)
    return render_template('guided_continue.html',
        last_lesson_num=last_lesson_num,
        last_lesson_name=last_lesson_name,
        continue_url=continue_url,
        restart_url=restart_url,
    )

@app.route('/login', methods=['GET', 'POST'])
def login():
    # There is no login any more: this is a public version that saves
    # nothing about students (no names, IDs or emails). Old links and
    # bookmarks land on the Tutorial or on Exploration.
    flow = request.values.get('flow', '')
    if flow == 'guided':
        return redirect(url_for('guided_dashboard', mode='advanced'))
    return redirect(url_for('explore_page', page=1, mode='advanced'))

@app.route('/guest')
def guest_login():
    # Was: create a guest file, then open Exploration. Now nothing is saved.
    return redirect(url_for('explore_page', page=1, mode='advanced'))

@app.route('/index', methods=['GET'])
def index():
    # The old open-ended start page (templates/index.html). Exploration is
    # now five guided pages (explore_page below), so old links land on its
    # first page. The previous version of this route is in
    # _backup_before_exploration_pages/app.py.
    return redirect(url_for('explore_page', page=1, user_id=request.args.get('user_id'),
                            mode=request.args.get('mode', 'advanced')))
@app.route('/recommendations', methods=['GET'])
def recommendations():
    user_id = request.args.get('user_id')
    history = request.args.getlist('history')
    dislikes = request.args.getlist('dislikes')
    picked = request.args.get('video_id')
    vote = request.args.get('vote', 'like')
    epsilon = float(request.args.get('epsilon', 10))
    hybrid_mix = float(request.args.get('hybrid_mix', 50))
    # Videos already on screen, sent by "Recommend New Videos" so the next
    # set skips them.
    shown = request.args.getlist('shown')
    # After the guided lessons, the main feed defaults to advanced mode.
    mode = request.args.get('mode', 'advanced')

    user_path = user_file(user_id)
    with open(user_path, 'r', encoding='utf-8') as f:
        user_data = json.load(f)

    if picked:
        video = next((v for v in VIDEOS if str(v['id']) == picked), None)
        if video:
            user_data.setdefault('interaction_log', []).append({
                'title': video['title'],
                'type': vote,
                'video_path': video['filename'],
                'tags': video['tags']
            })
            if vote == 'like':
                if picked not in history: history.append(picked)
            else:
                if picked not in dislikes: dislikes.append(picked)

        user_data['clicks_count'] = user_data.get('clicks_count', 0) + 1

    # --- CLEANED UP CHART DATA LOGIC ---
    likes_tags = Counter(tag for vid in VIDEOS if str(vid['id']) in history for tag in vid.get('tags', []))
    dislikes_tags = Counter(tag for vid in VIDEOS if str(vid['id']) in dislikes for tag in vid.get('tags', []))

    # Sort tags dynamically: Most liked on the left, most disliked on the right
    all_tags = sorted(
        set(likes_tags) | set(dislikes_tags),
        key=lambda t: likes_tags.get(t, 0) - dislikes_tags.get(t, 0),
        reverse=True
    )

    chart_data = {
        'labels': all_tags,
        'likes_data': [likes_tags.get(t, 0) for t in all_tags],
        'dislikes_data': [-dislikes_tags.get(t, 0) for t in all_tags]
    }
    # -----------------------------------

    # ADVANCED MODE -- uses the module-level CHARACTERS, which carries
    # each character's "dislikes" so their maps also get a red region.

    character_stats = []
    if mode == 'advanced':
        def dot_product(v1, v2):
            return sum(v1.get(k, 0) * v2.get(k, 0) for k in set(v1) | set(v2))

        def magnitude(v):
            return math.sqrt(sum(val**2 for val in v.values()))

        user_vec = dict(likes_tags)
        mag_u = magnitude(user_vec)

        for char in CHARACTERS:
            profile = char['profile']

            mag_c = magnitude(profile)
            if mag_u == 0 or mag_c == 0:
                match_pct = 0
            else:
                match_pct = int((dot_product(user_vec, profile) / (mag_u * mag_c)) * 100)

            sorted_profile = sorted(profile.items(), key=lambda x: x[1], reverse=True)
            user_overlap = [user_vec.get(k, 0) for k, v in sorted_profile]

            char_zones, char_animals = _character_profile_zones(
                profile, dislike_tags=char.get('dislikes'))

            character_stats.append({
                "id": char["id"],
                "name": char["name"],
                "emoji": char["emoji"],
                "labels": [k for k, v in sorted_profile],
                "data": [v for k, v in sorted_profile],
                "user_data": user_overlap,
                "match": match_pct,
                # Topic map drawn with the same rules as the guided lessons.
                "zones": char_zones,
                "animals": char_animals,
            })

        character_stats.sort(key=lambda x: x['match'], reverse=True)

    # The Collaborative slider now sets an exact number of crowd picks, so the
    # count under the slider always matches the labels on the cards.
    # hybrid_mix is the share of the EXPLORE cards that are Collaborative
    # (the second slider only covers Explore), so count it out of the
    # Explore cards, not out of all 3.
    n_explore = int(round(3 * (epsilon / 100.0)))
    n_collab = int(round(n_explore * (hybrid_mix / 100.0)))
    # demo_only=True: neighbours are the characters shown in the sidebar
    # (Leo, Ava, Mia, Sam, Zoe). Without it the search looked in users/, where
    # those files have empty histories, so no collaborative pick was possible.
    picks = recommend_batch(history, dislikes, current_user_id=user_id, k=3,
                            epsilon=epsilon, hybrid_mix=hybrid_mix,
                            demo_only=True, force_collab=n_collab,
                            exclude=shown, collab_only_explore=True)
    # If the slider asked for collaborative cards and the crowd could not fill
    # them, say so. The old behaviour was to quietly substitute content picks,
    # which made a working slider look broken.
    collab_short = max(0, n_collab - sum(1 for p in picks if p.get('is_collab')))
    # Order cards to match both sliders left-to-right: exploit (orange) before
    # explore (blue), and within each, content-based (green) before
    # collaborative (purple).
    picks.sort(key=lambda p: (1 if p.get('exploration') else 0,
                              1 if p.get('is_collab') else 0))

    # Per-tag evidence so the card tags are colour coded the same way as the
    # guided lessons: green = liked, red = disliked, yellow = both, white =
    # never rated. Shade intensity grows with how often it was rated.
    _fam_pos, _fam_neg = Counter(), Counter()
    for _vid_id in history:
        _v = next((x for x in VIDEOS if str(x['id']) == _vid_id), None)
        if _v:
            for _f in {get_parent_tag(t) for t in _v.get('tags', [])}:
                _fam_pos[_f] += 1
    for _vid_id in dislikes:
        _v = next((x for x in VIDEOS if str(x['id']) == _vid_id), None)
        if _v:
            for _f in {get_parent_tag(t) for t in _v.get('tags', [])}:
                _fam_neg[_f] += 1

    def _tag_evidence(raw_tag):
        p = get_parent_tag(raw_tag)
        pos, neg = _fam_pos.get(p, 0), _fam_neg.get(p, 0)
        if pos and neg:
            return {'tag': raw_tag, 'cls': 'mixed', 'level': 2}
        if pos:
            return {'tag': raw_tag, 'cls': 'pos',
                    'level': 1 if pos <= 1 else (2 if pos <= 3 else 3)}
        if neg:
            return {'tag': raw_tag, 'cls': 'neg',
                    'level': 1 if neg <= 1 else (2 if neg <= 3 else 3)}
        return {'tag': raw_tag, 'cls': 'unknown', 'level': 0}

    for _pk in picks:
        if isinstance(_pk, dict) and _pk.get('video'):
            _pk['tags_ev'] = [_tag_evidence(t) for t in _pk['video'].get('tags', [])]

    user_data['recommendations'] = [item['video']['title'] for item in picks]
    user_data['epsilon'] = epsilon
    user_data['mode'] = mode
    with open(user_path, 'w', encoding='utf-8') as f:
        json.dump(user_data, f, indent=2)

    # The student's own topic map, coloured from everything they have rated so
    # far. The page re-renders on every Like/Dislike, so it updates each time.
    user_zones, user_animals = _mary_profile_zones(history, dislikes)

    # Everything shown so far, for the next "Recommend New Videos" click.
    shown_next = list(shown)
    for _pk in picks:
        if str(_pk['video']['id']) not in shown_next:
            shown_next.append(str(_pk['video']['id']))

    return render_template('recommendations_similar.html',
                           shown=shown_next,
                           collab_short=collab_short,
                           user_zones=user_zones,
                           user_animals=user_animals,
                           history=history,
                           dislikes=dislikes,
                           recommendations=picks,
                           user_id=user_id,
                           epsilon=epsilon,
                           hybrid_mix=hybrid_mix,
                           chart_data=chart_data,
                           interaction_log=user_data.get('interaction_log', []),
                           mode=mode,
                           characters=character_stats)


def recommend_batch(history, dislikes, current_user_id=None, k=3, epsilon=10, hybrid_mix=50, demo_only=False, dislike_penalty=10, force_collab=None,
                    exclude=None, collab_only_explore=False, neighbors=None):
    # neighbors: optional list of demo user ids (e.g. ['leo', 'ava']) to use
    #   as the only similar people. Lesson 3 shows just Leo and Ava, so only
    #   their likes may appear as Collaborative picks there.
    # exclude: video ids to skip (already shown on the page), so "Recommend
    #   New Videos" brings a fresh set. Ignored if it would leave too few.
    # collab_only_explore: force_collab counts Collaborative cards among the
    #   Explore cards only (Exploit cards are never Collaborative).
    # Both are off by default, so other callers behave exactly as before.
    unseen = [v for v in VIDEOS if str(v['id']) not in history and str(v['id']) not in dislikes]
    if exclude:
        _ex = {str(x) for x in exclude}
        _fresh = [v for v in unseen if str(v['id']) not in _ex]
        if len(_fresh) >= max(k, 6):
            unseen = _fresh
    picks = []

    if not history and not dislikes:
        random_picks = [{'video': v, 'exploration': True, 'score': 0, 'breakdown_dict': None, 'is_collab': False} for v in random.sample(unseen, min(k, len(unseen)))]
        return picks + random_picks

    # BRAIN 1: CONTENT (Tag Families)
    tag_weights = Counter()
    for vid_id in history:
        video = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if video:
            for tag in video.get('tags', []): tag_weights[get_parent_tag(tag)] += 1

    for vid_id in dislikes:
        video = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if video:
            for tag in video.get('tags', []): tag_weights[get_parent_tag(tag)] -= dislike_penalty

    # BRAIN 2: CROWD (Nearest Neighbors)
    # Two people count as "similar" when their taste overlaps. That overlap is
    # measured two ways, because measuring it only one way used to break the
    # whole brain:
    #
    #   1. SAME VIDEOS  - they liked the exact same clip. Strongest signal, so
    #      it is worth double.
    #   2. SAME TOPICS  - they like the same tag families (cats, ocean, space).
    #      Weaker, but it is what makes the brain work at all.
    #
    # Rule 2 is not a nicety. The demo characters have only rated 26 of the 175
    # videos, so a student whose first few likes fall outside those 26 used to
    # match nobody, every crowd score came out 0, and the Collaborative slider
    # silently handed back content picks. Topic overlap means a student who
    # likes any cat video is immediately near Leo and Ava.
    my_families = set()
    for vid_id in history:
        video = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
        if video:
            my_families |= {get_parent_tag(t) for t in video.get('tags', [])}

    neighbor_likes = Counter()
    neighbor_names_by_vid = defaultdict(list)   # vid_id -> [neighbor names who liked it]
    if current_user_id or demo_only:
        search_dir = DEMO_USERS_DIR if demo_only else USERS_DIR
        # A missing folder (e.g. demo_users/ not copied over) must not crash
        # the page: it just means no neighbours are found.
        neighbor_files = os.listdir(search_dir) if os.path.isdir(search_dir) else []
        if not neighbor_files and demo_only:
            print(f"[recommend_batch] WARNING: no demo users found in {search_dir}")
        if neighbors:
            _keep = {f"{n}.json" for n in neighbors}
            neighbor_files = [f for f in neighbor_files if f in _keep]
        for filename in neighbor_files:
            if not filename.endswith('.json') or filename == f"{current_user_id}.json":
                continue
            try:
                with open(os.path.join(search_dir, filename), 'r', encoding='utf-8') as f:
                    other_user = json.load(f)

                other_name = other_user.get('name') or filename[:-5].capitalize()
                other_history = [str(next((v for v in VIDEOS if v['title'] == log['title']), {}).get('id'))
                                 for log in other_user.get('interaction_log', []) if log.get('type') == 'like']

                other_families = set()
                for vid_id in other_history:
                    ov = next((v for v in VIDEOS if str(v['id']) == vid_id), None)
                    if ov:
                        other_families |= {get_parent_tag(t) for t in ov.get('tags', [])}

                shared_videos = len(set(history).intersection(set(other_history)))
                shared_topics = len(my_families.intersection(other_families))
                similarity = shared_videos * 2 + shared_topics

                if similarity > 0:
                    for vid_id in other_history:
                        neighbor_likes[vid_id] += similarity
                        if other_name not in neighbor_names_by_vid[vid_id]:
                            neighbor_names_by_vid[vid_id].append(other_name)
            except:
                pass

    # THE HYBRID MIXER
    content_weight = (100 - hybrid_mix) / 100.0
    crowd_weight = hybrid_mix / 100.0

    scored_unseen = []
    for v in unseen:
        vid_id_str = str(v['id'])

        # 1. Get Content Score
        content_score = 0
        content_breakdown = []
        video_families = {}
        for tag in v.get('tags', []):
            parent = get_parent_tag(tag)
            if parent not in video_families: video_families[parent] = []
            video_families[parent].append(tag)

        for parent, original_tags in video_families.items():
            weight = tag_weights.get(parent, 0)
            if weight != 0:
                content_score += weight
                content_breakdown.append({
                    'family': parent,
                    'points': weight,
                    'found_tags': original_tags
                })

        # 2. Get Crowd Score
        crowd_score = neighbor_likes.get(vid_id_str, 0) * 3

        # 3. Blend them
        # Collab-surprise penalty: when crowd_weight is high, penalise videos content already
        # predicts strongly — this surfaces crowd-only discoveries (e.g. ocean videos) above
        # videos that both content AND crowd recommend (e.g. more cat videos).
        surprise_penalty = content_score * crowd_weight * 0.15
        final_score = round((content_score * content_weight) + (crowd_score * crowd_weight) - surprise_penalty, 2)

        breakdown_dict = {
            'content_score': content_score,
            'content_weight': round(content_weight * 100),
            'content_details': content_breakdown,
            'crowd_score': crowd_score,
            'crowd_weight': round(crowd_weight * 100),
            'final_score': final_score
        }

        scored_unseen.append({
            'video': v,
            'score': final_score,
            'breakdown_dict': breakdown_dict,
            # Raw crowd score, kept so force_collab can tell which videos a
            # similar person actually liked, independent of the slider weights.
            'crowd_score': crowd_score,
            'is_collab': (crowd_score * crowd_weight) > (content_score * content_weight) and crowd_score > 0,
            'neighbor_names': neighbor_names_by_vid.get(vid_id_str, [])
        })

    # EXPLORE / EXPLOIT FILTER
    num_explore = round(k * (epsilon / 100))
    flags = [True] * num_explore + [False] * (k - num_explore)
    random.shuffle(flags)

    # Optional second quota. Every card really has two independent properties:
    # how it was picked (explore vs exploit) and which brain earned its score
    # (content vs crowd). Without force_collab the second one is only inferred
    # from the score weights, so the Collaborative slider and the card labels
    # can disagree. With it, the slider sets an exact count, the same way the
    # Lesson 3 page works.
    if force_collab is None:
        collab_flags = [None] * k
    elif collab_only_explore:
        # Collaborative is a kind of Explore: put the Collaborative cards on
        # Explore slots only, and leave Exploit slots unrestricted.
        explore_slots = [i for i, f in enumerate(flags) if f]
        n_c = max(0, min(len(explore_slots), int(force_collab)))
        chosen = set(random.sample(explore_slots, n_c))
        collab_flags = [(i in chosen) if flags[i] else None for i in range(k)]
    else:
        n_c = max(0, min(k, int(force_collab)))
        collab_flags = [True] * n_c + [False] * (k - n_c)
        random.shuffle(collab_flags)

    def _pick_from(pool, is_explore):
        if is_explore:
            neutral = [s for s in pool if s['score'] >= 0]
            if neutral:
                m = min(s['score'] for s in neutral)
                return random.choice([s for s in neutral if s['score'] == m])
            return random.choice(pool)
        m = max(s['score'] for s in pool)
        return random.choice([s for s in pool if s['score'] == m])

    for is_explore, want_collab in zip(flags, collab_flags):
        if not scored_unseen: break

        pool = scored_unseen
        if want_collab is not None:
            # Only videos a similar person liked can be collaborative picks.
            if want_collab:
                subset = [s for s in scored_unseen if s['crowd_score'] > 0]
            else:
                subset = [s for s in scored_unseen if s['crowd_score'] == 0]
            # If the crowd hasn't watched enough yet, fall back to any video
            # rather than showing fewer than k cards.
            if subset:
                pool = subset

        choice = _pick_from(pool, is_explore)
        choice['exploration'] = is_explore
        if want_collab is not None:
            choice['is_collab'] = bool(want_collab) and choice['crowd_score'] > 0
        picks.append(choice)
        scored_unseen.remove(choice)

    return picks

@app.route('/save_survey', methods=['POST'])
def save_survey():
    data = request.get_json()
    user_id = data.get('user_id')
    answer = data.get('answer')
    user_path = user_file(user_id)
    if os.path.exists(user_path):
        with open(user_path, 'r', encoding='utf-8') as f:
            user_data = json.load(f)
        user_data.setdefault('survey_answers', []).append({'q1': answer})
        with open(user_path, 'w', encoding='utf-8') as f:
            json.dump(user_data, f, indent=2)
        return jsonify(user_data), 200
    return jsonify({"status": "error"}), 404

# ═════════════════════════════════════════════════════════════════════════
#  GUIDED EXPLORATION: five pages, each with one goal
# ═════════════════════════════════════════════════════════════════════════
#  1 Build Your Profile   blank profile, like 3 videos
#  2 Exploit Mode         slider locked on 3 Exploit, "Who's Like You" hidden
#  3 Explore Mode         2 Explore / 1 Exploit, second slider on Content
#  4 Grow a New Interest  like 3 videos of a new topic; it moves to Exploit
#  5 People Like You      3 Explore, 2 Collaborative / 1 Content, panel shown
#
#  Everything a page shows comes from its URL: the likes (history) and
#  dislikes of THIS session only. Nothing is read back from the student's
#  file or from sessionStorage, so old likes can never leak in. Each page
#  also carries the likes the student had when they arrived on it (e2h,
#  e2d ... e5h, e5d). Reloading a page, the browser Back arrow and the
#  page's own Back button all bring that page back to how it was on arrival.
import zlib

EXPLORE_TOTAL = 5
EXPLORE_START_LIKES = 3      # Page 1: likes needed before Next
EXPLORE_MIN_RECS = 2         # Recommend clicks needed on pages 2, 3 and 5
# Sea Turtle Discovery (129) looks like the same clip as Ocean Turtle
# Adventure (120), which Lesson 3 uses, so exploration never shows it.
EXPLORE_HIDDEN_IDS = {'129'}
# A video whose file is missing from static/videos would show a black card
# (e.g. 19, don-skydiving.mp4), so exploration leaves those out too.
_VIDEO_DIR = os.path.join(BASE, 'static', 'videos')
if os.path.isdir(_VIDEO_DIR) and os.listdir(_VIDEO_DIR):
    EXPLORE_HIDDEN_IDS |= {str(v['id']) for v in VIDEOS
                           if not os.path.exists(os.path.join(BASE, 'static', v['filename']))}
# The similar people on Page 5. Their pictures are in static/.
EXPLORE_PEOPLE_NAMES = ['Sam', 'Mia', 'Zoe', 'Leo', 'Ava']

EXPLORE_PAGES = {
    1: {'title': 'Build Your Profile'},
    2: {'title': 'Exploit Mode',
        # explore slider: start value, target value, locked?
        'explore': (0, 0, True), 'collab': (0, 0, True)},
    3: {'title': 'Explore Mode',
        'explore': (0, 2, False), 'collab': (0, 0, True)},
    4: {'title': 'Grow a New Interest',
        'explore': (2, 2, True), 'collab': (0, 0, True)},
    5: {'title': 'People Like You',
        'explore': (2, 3, False), 'collab': (0, 2, False)},
}

_VID = {str(v['id']): v for v in VIDEOS}
_WILDLIFE_TAGS = set(dict(ANIMAL_GROUPS).get('Wildlife', []))
# How a topic is written in sentences: "Cat videos", "Not dog videos".
EXPLORE_TOPIC_NAME = {
    'Cats': 'Cat', 'Dogs': 'Dog', 'Space': 'Space', 'Ocean': 'Ocean',
    'Volcano': 'Volcano', 'Art': 'Art', 'Food': 'Food', 'Sports': 'Sports',
    'Humor': 'Funny', 'Nature': 'Nature', 'Dance': 'Dance',
    'Wildlife': 'Wildlife',
}


# Tags too broad to show an interest: a cat video and a turtle video are both
# 'animal'. (Funny counts as a real interest here: Humor is a map region.)
EXPLORE_BROAD_FAMILIES = {'animal', 'nature', 'cute', 'playful', 'colorful'}
EXPLORE_FAMILY_LABEL = {'unreal/funny': 'funny', 'mountain': 'volcano & mountain'}


def explore_topic(v):
    """The map region a video belongs to (the same regions the profile map
    shows), or Wildlife for birds, bears, giraffes... None if it has none."""
    raw = set(v.get('tags', []))
    if raw & {'dancing', 'dance'}:
        return 'Dance'
    parents = {get_parent_tag(t) for t in raw}
    for name, fams in ZONE_FAMILIES:
        if parents & set(fams):
            return name
    if raw & _WILDLIFE_TAGS:
        return 'Wildlife'
    return None


def _ids(csv):
    return [x for x in (csv or '').split(',') if x in _VID]


def _csv(ids):
    return ','.join(ids)


class ExploreProfile:
    """What the recommender knows about the student: likes and dislikes of
    this session, the same +1 / -1 tag scoring as Lesson 2, and the colour of
    every tag (green liked, red disliked, yellow both, white never rated)."""

    def __init__(self, likes, dislikes):
        self.likes = [i for i in likes if i in _VID]
        self.dislikes = [i for i in dislikes if i in _VID and i not in self.likes]
        self.rated = set(self.likes) | set(self.dislikes)
        self.tw = Counter()
        self.fam_pos, self.fam_neg = Counter(), Counter()
        for i in self.likes:
            tags = _VID[i].get('tags', [])
            for t in tags:
                self.tw[get_parent_tag(t)] += 1
            for f in {get_parent_tag(t) for t in tags}:
                self.fam_pos[f] += 1
        for i in self.dislikes:
            tags = _VID[i].get('tags', [])
            for t in tags:
                self.tw[get_parent_tag(t)] -= 1
            for f in {get_parent_tag(t) for t in tags}:
                self.fam_neg[f] += 1
        self.topic_likes = Counter(explore_topic(_VID[i]) for i in self.likes)
        self.topic_likes.pop(None, None)
        self.topic_dislikes = Counter(explore_topic(_VID[i]) for i in self.dislikes)
        self.topic_dislikes.pop(None, None)

    def evidence(self, tag):
        p = get_parent_tag(tag)
        pos, neg = self.fam_pos.get(p, 0), self.fam_neg.get(p, 0)
        if pos and neg:
            return {'tag': tag, 'cls': 'mixed', 'level': 2}
        if pos:
            return {'tag': tag, 'cls': 'pos', 'level': 1 if pos <= 1 else (2 if pos <= 3 else 3)}
        if neg:
            return {'tag': tag, 'cls': 'neg', 'level': 1 if neg <= 1 else (2 if neg <= 3 else 3)}
        return {'tag': tag, 'cls': 'unknown', 'level': 0}

    def content_score(self, v):
        """One point for every time a liked video had a tag of the same
        family, minus one for every disliked one (Lesson 2's rule)."""
        fams = {}
        for t in v.get('tags', []):
            fams.setdefault(get_parent_tag(t), []).append(t)
        score, rows = 0, []
        for fam, tags in fams.items():
            w = self.tw.get(fam, 0)
            if w:
                score += w
                rows.append({'family': EXPLORE_FAMILY_LABEL.get(fam, fam), 'points': w,
                             'found_tags': tags})
        rows.sort(key=lambda r: -r['points'])
        return score, rows

    def all_white(self, v):
        """Explore: every tag is one the student has never rated."""
        return all(self.evidence(t)['cls'] == 'unknown' for t in v.get('tags', []))

    def has_real_green(self, v):
        """Exploit: at least one green tag that names a real topic. 'animal',
        'nature', 'cute'... are too broad: liking a cat video should not make
        a turtle video an Exploit pick (the Ocean Turtle bug)."""
        for t in v.get('tags', []):
            if self.evidence(t)['cls'] == 'pos' and get_parent_tag(t) not in EXPLORE_BROAD_FAMILIES:
                return True
        return False

    def nearly_white(self, v):
        """Collaborative: every tag is new to the student, apart from broad
        ones like 'animal' that almost every video shares."""
        return all(self.evidence(t)['cls'] == 'unknown' or get_parent_tag(t) in EXPLORE_BROAD_FAMILIES
                   for t in v.get('tags', []))

    def tastes(self):
        """'Cat videos' (green), 'Not dog videos' (red), most liked first."""
        out = [{'cls': 'shared', 'text': EXPLORE_TOPIC_NAME.get(t, t) + ' videos'}
               for t, _n in self.topic_likes.most_common()]
        out += [{'cls': 'no', 'text': 'Not ' + EXPLORE_TOPIC_NAME.get(t, t).lower() + ' videos'}
                for t, _n in self.topic_dislikes.most_common() if t not in self.topic_likes]
        return out


def _title_key(v):
    return ' '.join(v.get('title', '').lower().split())


def _unrated(profile, shown=()):
    shown = set(shown)
    rated_titles = {_title_key(_VID[i]) for i in profile.rated if i in _VID}
    shown_titles = {_title_key(_VID[i]) for i in shown if i in _VID}
    return [v for v in VIDEOS
            if str(v['id']) not in profile.rated
            and str(v['id']) not in EXPLORE_HIDDEN_IDS
            and str(v['id']) not in shown
            and _title_key(v) not in rated_titles
            and _title_key(v) not in shown_titles]


def _map_levels(zones, animals, likes, dislikes):
    fam_map = dict(ZONE_FAMILIES)
    animal_tags = {t for _, ts in ANIMAL_GROUPS for t in ts}
    generic = {'animal', 'animals'}

    def belongs(v, name):
        raw = set(v.get('tags', [])) - generic
        if name == 'Dance':
            return bool(raw & {'dancing', 'dance'})
        if name == 'Animals':
            return bool(raw & animal_tags)
        fams = set(fam_map.get(name, []))
        if name == 'Nature':
            fams |= set(fam_map.get('Ocean', [])) | set(fam_map.get('Mountain', [])) \
                | set(fam_map.get('Volcano', []))
        return any(get_parent_tag(t) in fams or t in fams for t in raw)

    def level(name, status):
        if status not in ('like', 'dislike'):
            return 0
        ids = likes if status == 'like' else dislikes
        n = sum(1 for i in ids if i in _VID and belongs(_VID[i], name))
        return min(3, max(1, n))

    for z in zones:
        z['level'] = level(z['name'], z.get('status'))
    for key, name in (('cats', 'Cats'), ('dogs', 'Dogs'),
                      ('ocean', 'Ocean'), ('volcano', 'Volcano')):
        if key in animals:
            animals[key]['level'] = level(name, animals[key].get('status'))
    return zones, animals


def explore_people(likes, dislikes):
    """Five simulated people built from the student's likes when they arrive
    on Page 5. The same likes always give the same five people (the random
    choices are seeded by them), so the panel does not change while the
    student is on the page, and changes only if their likes change.

    Each person:
      * liked some of the SAME videos as the student (that overlap is what
        makes them similar): 2 very similar, 2 somewhat, 1 barely;
      * likes 1-2 topics the student has never rated, 3-4 videos each. These
        drive the Collaborative recommendations, and every person brings
        different ones, so the name on a card means something.
    """
    prof = ExploreProfile(likes, dislikes)
    seed = zlib.crc32(('|'.join(sorted(prof.likes)) + '#' +
                       '|'.join(sorted(prof.dislikes))).encode('utf-8'))
    rng = random.Random(seed)

    my_likes = list(prof.likes)
    n = len(my_likes)
    rated_topics = set(prof.topic_likes) | set(prof.topic_dislikes)

    # Topics the student has never rated, with enough unrated videos left.
    by_topic = defaultdict(list)
    for v in _unrated(prof):
        t = explore_topic(v)
        if t and prof.nearly_white(v):
            by_topic[t].append(v)
    new_topics = [t for t in sorted(by_topic) if t not in rated_topics and len(by_topic[t]) >= 3]
    rng.shuffle(new_topics)

    # (videos shared with the student, number of new topics)
    if n >= 5:
        shared_counts = [n, n - 1, (n + 1) // 2, max(2, n // 3), 1]
    elif n >= 3:
        shared_counts = [n, n - 1, n - 1, 1, 1]
    else:
        shared_counts = [max(1, n)] * 2 + [1] * 3
    new_counts = [1, 1, 2, 2, 2]

    # Hand out the new topics so that everyone brings something different.
    # If the student has rated almost every topic, people share what is left.
    wanted = sum(new_counts)
    pool = list(new_topics)
    while pool and len(pool) < wanted:
        pool += new_topics
    names = list(EXPLORE_PEOPLE_NAMES)
    rng.shuffle(names)

    people, k = [], 0
    for i, name in enumerate(names):
        shared = rng.sample(my_likes, min(len(my_likes), shared_counts[i])) if my_likes else []
        mine = []
        for _ in range(new_counts[i]):
            if k < len(pool) and pool[k] not in mine:
                mine.append(pool[k])
            k += 1
        own_videos = []
        for t in mine:
            vids = sorted(by_topic[t], key=lambda v: v['id'])
            own_videos += [str(v['id']) for v in rng.sample(vids, min(len(vids), rng.choice([3, 4])))]
        liked = shared + own_videos
        zones, animals = _map_levels(*_mary_profile_zones(liked, []), liked, [])
        shared_topics = []
        for vid in shared:
            t = explore_topic(_VID[vid])
            if t and t not in shared_topics:
                shared_topics.append(t)
        people.append({
            'name': name,
            'shared': len(shared),
            'mine': n,
            'match': int(round(100.0 * len(shared) / n)) if n else 0,
            'shared_topics': shared_topics,
            'new_topics': mine,
            'liked': liked,
            'zones': zones,
            'animals': animals,
        })
    people.sort(key=lambda p: (-p['shared'], len(p['new_topics']), p['name']))
    for p in people:
        pct = p['match']
        p['tier'] = 'very' if pct >= 75 else ('somewhat' if pct >= 30 else 'barely')
        p['tastes'] = (
            [{'cls': 'shared', 'text': EXPLORE_TOPIC_NAME.get(t, t) + ' videos'} for t in p['shared_topics']]
            + [{'cls': 'own', 'text': EXPLORE_TOPIC_NAME.get(t, t) + ' videos'} for t in p['new_topics']])
    return people


def explore_recommend(page, prof, n_explore, n_collab, shown, people=None,
                      target=None, target_count=0, arrival=None):
    """Pick the three cards. Returns a list of dicts for the template.
    arrival: the profile when the student arrived on the page. Collaborative
    videos must have been new to the student then."""
    arrival = arrival or prof
    n_explore = max(0, min(3, n_explore))
    n_collab = max(0, min(n_explore, n_collab))
    n_exploit = 3 - n_explore
    n_content_explore = n_explore - n_collab

    fresh = _unrated(prof, shown)
    everything = _unrated(prof)
    used = set()
    used_titles = set()

    def pick(cands, k, rank=None, band=None):
        cands = [v for v in cands if str(v['id']) not in used
                 and _title_key(v) not in used_titles]
        uniq, seen = [], set()
        for v in cands:
            if _title_key(v) not in seen:
                seen.add(_title_key(v))
                uniq.append(v)
        cands = uniq
        if rank:
            cands.sort(key=rank, reverse=True)
        if band:
            cands = cands[:max(band, k)]
        out = rng_pick(cands, k)
        used.update(str(v['id']) for v in out)
        used_titles.update(_title_key(v) for v in out)
        return out

    def rng_pick(cands, k):
        return random.sample(cands, min(k, len(cands)))

    def with_fallback(fn, k):
        got = fn(fresh, k)
        if len(got) < k:                       # ran out of new ones
            got += fn(everything, k - len(got))
        return got

    def score_of(v):
        return prof.content_score(v)[0]

    cards = []

    # ── Page 1: the system knows nothing yet, so any three videos ──
    if page == 1:
        for v in with_fallback(lambda pool, k: pick(pool, k), 3):
            cards.append(_explore_card(v, prof, 'start'))
        return cards

    # ── Exploit: high scorers with a real green tag ──
    exploit = []
    if n_exploit:
        if target and target_count >= TOPIC_MIN_LIKES:
            # Page 4: the new topic is now an interest -> it is Exploited.
            exploit += with_fallback(
                lambda pool, k: pick([v for v in pool if topic_match(v, target)
                                      and score_of(v) > 0], k, rank=score_of), 1)
        def exploit_pool(pool, k):
            c = [v for v in pool if prof.has_real_green(v) and score_of(v) > 0]
            return pick(c, k, rank=score_of, band=20)
        exploit += with_fallback(exploit_pool, n_exploit - len(exploit))
        if len(exploit) < n_exploit:            # nothing has a real green tag
            exploit += pick([v for v in everything if score_of(v) > 0],
                            n_exploit - len(exploit), rank=score_of)

    # ── Collaborative: topics people like you like, and you never rated ──
    collab = []
    if n_collab and people:
        def topic_points(t):
            rows = [{'name': p['name'], 'points': p['shared'], 'match': p['match'],
                     'shared': p['shared'], 'mine': p['mine'],
                     'topic': EXPLORE_TOPIC_NAME.get(t, t).lower()}
                    for p in people if t in p['new_topics']]
            rows.sort(key=lambda r: -r['points'])
            return rows
        # A topic stops being Collaborative once it is the student's own
        # interest (3 likes); then Exploit takes over, like ocean in Lesson 3.
        topics = {t for p in people for t in p['new_topics']
                  if prof.topic_likes.get(t, 0) < TOPIC_MIN_LIKES}
        weights = {t: sum(r['points'] for r in topic_points(t)) for t in topics}
        chosen = []
        avail = [t for t in topics if weights[t] > 0]
        while avail and len(chosen) < n_collab:
            t = random.choices(avail, weights=[weights[x] for x in avail])[0]
            chosen.append(t)
            avail.remove(t)
        # If there are fewer topics than slots, the best topic fills the rest.
        while chosen and len(chosen) < n_collab:
            chosen.append(max(chosen, key=lambda t: weights[t]))
        for t in chosen:
            rows = topic_points(t)
            liked_by = {vid for p in people if t in p['new_topics'] for vid in p['liked']}
            def topic_pool(pool, k, t=t, liked_by=liked_by):
                c = [v for v in pool if explore_topic(v) == t and arrival.nearly_white(v)]
                if not c:
                    return []
                # Prefer videos a similar person actually liked, then ones
                # whose tags are all new to the student.
                pref = lambda v: (str(v['id']) in liked_by, prof.all_white(v))
                top = max(pref(v) for v in c)
                return pick([v for v in c if pref(v) == top], k)
            got = with_fallback(topic_pool, 1)
            for v in got:
                collab.append((v, rows))

    # ── Content-Based Explore: every tag is new to the student ──
    explore = []
    n_more = n_content_explore + (n_collab - len(collab))   # empty collab slots
    if n_more:
        if target and 0 < target_count < TOPIC_MIN_LIKES:
            # Page 4: the student has started on a new topic but liked fewer
            # than 3 of it, so the recommender is still exploring it.
            explore += with_fallback(
                lambda pool, k: pick([v for v in pool if topic_match(v, target)], k), 1)
        # Once the new topic is an interest it is not new any more, so it
        # never comes back as Explore (even a video of it with white tags).
        done_topic = target if (target and target_count >= TOPIC_MIN_LIKES) else None
        explore += with_fallback(
            lambda pool, k: pick([v for v in pool if prof.all_white(v)
                                  and (not done_topic or not topic_match(v, done_topic))], k),
            n_more - len(explore))
        if len(explore) < n_more:
            explore += pick([v for v in everything if score_of(v) <= 0], n_more - len(explore))

    for v in exploit:
        cards.append(_explore_card(v, prof, 'exploit',
                                   new_interest=bool(target and topic_match(v, target))))
    for v in explore:
        cards.append(_explore_card(v, prof, 'content',
                                   growing=bool(target and topic_match(v, target))))
    for v, rows in collab:
        cards.append(_explore_card(v, prof, 'collab', people_rows=rows))
    # Always three cards. With no likes yet (a student who jumped here with
    # the page numbers) there is nothing to Exploit, so the empty slots
    # Explore instead.
    if len(cards) < 3:
        for v in with_fallback(lambda pool, k: pick(pool, k), 3 - len(cards)):
            cards.append(_explore_card(v, prof, 'content'))
    return cards


def _explore_card(v, prof, kind, people_rows=None, new_interest=False, growing=False):
    content, content_rows = prof.content_score(v)
    collab_pts = sum(r['points'] for r in (people_rows or []))
    return {
        'video': v,
        'kind': kind,                                  # start / exploit / content / collab
        'exploration': kind in ('content', 'collab'),
        'is_collab': kind == 'collab',
        'topic': explore_topic(v),
        'topic_name': EXPLORE_TOPIC_NAME.get(explore_topic(v), 'Other'),
        'tags_ev': [prof.evidence(t) for t in v.get('tags', [])],
        'content_score': content,
        'content_rows': content_rows,
        'people': people_rows or [],
        'collab_score': collab_pts,
        'score': content + collab_pts,
        'new_interest': new_interest,
        'growing': growing,
    }


def topic_match(v, t):
    if not t:
        return False
    if explore_topic(v) == t:
        return True
    raw = set(v.get('tags', [])) - {'animal', 'animals'}
    if t == 'Dance':
        return bool(raw & {'dancing', 'dance'})
    if t == 'Wildlife':
        return bool(raw & _WILDLIFE_TAGS)
    fams = set(dict(ZONE_FAMILIES).get(t, []))
    return any(get_parent_tag(x) in fams or x in fams for x in raw)


def _explore_target(prof, entry_likes, entry_dislikes=()):
    """Page 4: the new topic the student is growing. A topic counts once the
    student likes a video of it that was new to them when they arrived on
    the page (its tags were all white). The count is how many videos of that
    topic they have liked on this page."""
    arrival = ExploreProfile(entry_likes, entry_dislikes)
    entry = set(entry_likes)
    new_topics, counts, first_seen = set(), Counter(), {}
    for idx, i in enumerate(prof.likes):
        if i in entry:
            continue
        t = explore_topic(_VID[i])
        if not t:
            continue
        counts[t] += 1
        first_seen.setdefault(t, idx)
        if arrival.nearly_white(_VID[i]):
            new_topics.add(t)
    if not new_topics:
        return None, 0
    page_likes = [_VID[i] for i in prof.likes if i not in entry]
    counts = Counter({t: sum(1 for v in page_likes if topic_match(v, t)) for t in new_topics})
    t = sorted(new_topics, key=lambda x: (-counts[x], first_seen[x]))[0]
    return t, counts[t]


def _explore_url(page, user_id, mode, likes, dislikes, entries, **extra):
    """URL of an exploration page. entries = {page: (likes, dislikes)} on
    arrival, for this page and the ones before it."""
    args = {'page': page, 'user_id': user_id, 'mode': mode,
            'history': likes, 'dislikes': dislikes}
    for p, (h, d) in entries.items():
        if 2 <= p <= page:
            args[f'e{p}h'] = _csv(h)
            args[f'e{p}d'] = _csv(d)
    args.update({k: v for k, v in extra.items() if v is not None})
    return url_for('explore_page', **args)


def _explore_log(user_id, page, vote, video):
    """Keep a research log of what was rated on which page. It is written to
    the student's file but never read back by these pages."""
    if not user_id:
        return
    p = user_file(user_id)
    if not os.path.exists(p):
        return
    try:
        with open(p, 'r', encoding='utf-8') as f:
            ud = json.load(f)
        ud.setdefault('exploration_log', []).append({
            'page': page, 'type': vote, 'video_id': str(video['id']),
            'title': video['title'], 'tags': video.get('tags', [])})
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(ud, f, indent=2)
    except Exception:
        pass


@app.route('/explore')
def explore_start():
    """Entry point: always a fresh, blank profile on Page 1."""
    return redirect(url_for('explore_page', page=1,
                            user_id=request.args.get('user_id'),
                            mode=request.args.get('mode', 'advanced')))


@app.route('/explore/<int:page>')
def explore_page(page):
    if page < 1 or page > EXPLORE_TOTAL:
        return redirect(url_for('explore_page', page=1, user_id=request.args.get('user_id')))
    cfg = EXPLORE_PAGES[page]
    user_id = request.args.get('user_id')
    mode = request.args.get('mode', 'advanced')

    # Arrival snapshots for this page and the earlier ones. Page 1 always
    # starts blank. Snapshots of later pages are dropped: going back to a
    # page starts it over, so nothing from a later page can leak back.
    entries = {1: ([], [])}
    for p in range(2, page + 1):
        entries[p] = (_ids(request.args.get(f'e{p}h')), _ids(request.args.get(f'e{p}d')))
    entry_likes, entry_dislikes = entries[page]

    likes = [i for i in request.args.getlist('history') if i in _VID]
    dislikes = [i for i in request.args.getlist('dislikes') if i in _VID]
    shown = [i for i in request.args.getlist('shown') if i in _VID]

    # Slider values (number of Explore cards, number of Collaborative cards)
    def _int(name, default):
        try:
            return int(request.args.get(name))
        except (TypeError, ValueError):
            return default
    if page == 1:
        n_explore, n_collab = 3, 0
        explore_target = collab_target = None
        explore_locked = collab_locked = True
    else:
        e0, explore_target, explore_locked = cfg['explore']
        c0, collab_target, collab_locked = cfg['collab']
        n_explore = e0 if explore_locked else max(0, min(3, _int('explore', e0)))
        n_collab = c0 if collab_locked else max(0, min(n_explore, _int('collab', c0)))
        if not explore_locked and n_explore == explore_target:
            explore_locked = True
        if not collab_locked:
            if n_explore != explore_target:
                n_collab, collab_locked = c0, True
            elif n_collab == collab_target:
                collab_locked = True
    at_target = page == 1 or (n_explore == explore_target and n_collab == collab_target)
    rating_on = page in (1, 4)
    gen_on = at_target

    # A Like or Dislike
    vote, picked = request.args.get('vote'), request.args.get('video_id')
    if picked in _VID and vote in ('like', 'dislike') and rating_on:
        if vote == 'like':
            if picked in dislikes:
                dislikes.remove(picked)
            if picked not in likes:
                likes.append(picked)
        else:
            if picked in likes:
                likes.remove(picked)
            if picked not in dislikes:
                dislikes.append(picked)
        _explore_log(user_id, page, vote, _VID[picked])

    # "Recommend New Videos" clicks, counted at the page's own setting
    recs = max(0, _int('recs', 0))
    if request.args.get('gen') == '1' and at_target:
        if page != 1 or len(likes) >= EXPLORE_START_LIKES:
            recs += 1

    prof = ExploreProfile(likes, dislikes)

    # Page 4: the new topic and how many of it the student has liked
    target, target_count = (None, 0)
    if page == 4:
        target, target_count = _explore_target(prof, entry_likes, entry_dislikes)

    # Page 5: the people like you, built from the likes on arrival
    people = explore_people(entry_likes, entry_dislikes) if page == 5 else None

    cards = explore_recommend(page, prof, n_explore, n_collab if page == 5 else 0,
                              shown, people=people, target=target,
                              target_count=target_count,
                              arrival=ExploreProfile(entry_likes, entry_dislikes))
    order = {'start': 0, 'collab': 0, 'content': 1, 'exploit': 2}
    cards.sort(key=lambda c: order[c['kind']])
    shown_next = list(shown) + [str(c['video']['id']) for c in cards
                                if str(c['video']['id']) not in shown]

    # Progress, mission steps and Next
    n_likes = len(prof.likes)
    if page == 1:
        unlocked = n_likes >= EXPLORE_START_LIKES and recs >= 1
    elif page in (2, 3, 5):
        unlocked = recs >= EXPLORE_MIN_RECS
    else:
        unlocked = target_count >= TOPIC_MIN_LIKES
    collab_short = max(0, (n_collab if page == 5 else 0) -
                       sum(1 for c in cards if c['kind'] == 'collab'))

    # Profile map, tag chart and history: this session's ratings only.
    zones, animals = _map_levels(*_mary_profile_zones(prof.likes, prof.dislikes),
                                 prof.likes, prof.dislikes)
    likes_tags = Counter(t for i in prof.likes for t in _VID[i].get('tags', []))
    dis_tags = Counter(t for i in prof.dislikes for t in _VID[i].get('tags', []))
    all_tags = sorted(set(likes_tags) | set(dis_tags),
                      key=lambda t: (-(likes_tags.get(t, 0) - dis_tags.get(t, 0)), t))
    chart_data = {'labels': all_tags,
                  'likes_data': [likes_tags.get(t, 0) for t in all_tags],
                  'dislikes_data': [-dis_tags.get(t, 0) for t in all_tags]}
    rated_log = [{'title': _VID[i]['title'], 'type': 'like', 'video_path': _VID[i]['filename'],
                  'tags': _VID[i].get('tags', [])} for i in prof.likes]
    rated_log += [{'title': _VID[i]['title'], 'type': 'dislike', 'video_path': _VID[i]['filename'],
                   'tags': _VID[i].get('tags', [])} for i in prof.dislikes]

    # Links
    entry_url = _explore_url(page, user_id, mode, entry_likes, entry_dislikes, entries)
    page_url = url_for('explore_page', page=page)
    next_url = None
    if page < EXPLORE_TOTAL:
        nxt = dict(entries)
        nxt[page + 1] = (prof.likes, prof.dislikes)
        next_url = _explore_url(page + 1, user_id, mode, prof.likes, prof.dislikes, nxt)
    else:
        next_url = url_for('start')
    prev_url = None
    if page > 1:
        h, d = entries[page - 1]
        prev_url = _explore_url(page - 1, user_id, mode, h, d, entries)

    # The page-number bar: the same component as the lessons. Every page is
    # a link. Going back starts that page over (its arrival likes); jumping
    # ahead takes the likes the student has now.
    nav_items = []
    for p in range(1, EXPLORE_TOTAL + 1):
        pid = f'explore-{p}'
        if p == page:
            nav_items.append({'num': p, 'id': pid, 'state': 'current', 'url': None})
        elif p < page:
            h, d = entries[p]
            nav_items.append({'num': p, 'id': pid, 'state': 'link',
                              'url': _explore_url(p, user_id, mode, h, d, entries)})
        else:
            ahead = dict(entries)
            for q in range(page + 1, p + 1):
                ahead[q] = (prof.likes, prof.dislikes)
            nav_items.append({'num': p, 'id': pid, 'state': 'link',
                              'url': _explore_url(p, user_id, mode, prof.likes,
                                                  prof.dislikes, ahead)})
    lesson_nav = {
        'label': 'Guided Practice',
        'current': page, 'current_id': f'explore-{page}',
        'total': EXPLORE_TOTAL, 'pages': nav_items,
        'toc_url': url_for('start'), 'toc_label': 'Home', 'toc_icon': '\u2302',
        'toc_title': 'Back to the start page',
    }

    resp = app.make_response(render_template(
        'explore_lab.html',
        page=page, total=EXPLORE_TOTAL, title=cfg['title'],
        lesson_nav=lesson_nav,
        user_id=user_id, mode=mode,
        history=prof.likes, dislikes=prof.dislikes, shown=shown_next,
        entries={p: {'h': _csv(h), 'd': _csv(d)} for p, (h, d) in entries.items() if p >= 2},
        recommendations=cards,
        n_explore=n_explore, n_collab=n_collab,
        explore_target=explore_target, collab_target=collab_target,
        explore_locked=explore_locked, collab_locked=collab_locked,
        at_target=at_target, rating_on=rating_on, gen_on=gen_on,
        recs=recs, min_recs=EXPLORE_MIN_RECS,
        n_likes=n_likes, start_likes=EXPLORE_START_LIKES,
        target=target, target_name=EXPLORE_TOPIC_NAME.get(target, target) if target else None,
        target_count=target_count, topic_goal=TOPIC_MIN_LIKES,
        target_in_exploit=any(c['new_interest'] for c in cards),
        people=people, collab_short=collab_short,
        tastes=prof.tastes(),
        user_zones=zones, user_animals=animals,
        chart_data=chart_data, interaction_log=rated_log,
        unlocked=unlocked, next_url=next_url, prev_url=prev_url,
        entry_url=entry_url, page_url=page_url,
    ))
    # Never serve these pages from the browser cache: the Back arrow must ask
    # the server again, which rebuilds the page from its URL.
    resp.headers['Cache-Control'] = 'no-store, must-revalidate'
    return resp


if __name__ == '__main__':
    app.run(debug=True)