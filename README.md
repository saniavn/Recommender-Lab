# Recommender Lab

#### Recommender Lab (previously Bandit Explorer) is an educational web application designed to teach middle school students how recommendation algorithms decide what content to show users. Students like and dislike videos and see how the recommender system uses those choices: matching the tags of videos they like (content-based filtering), balancing exploration (trying new things) and exploitation (showing what the user already likes), and using what similar people liked (collaborative filtering).

The app has three parts:

- **Tutorial:** three lessons that follow a character named Mary. Lesson 1: Introduction to Recommender Systems. Lesson 2: Exploit vs Explore. Lesson 3: Collaborative Filtering.
- **Guided Practice:** five pages where students try the same ideas with their own likes: Build Your Profile, Exploit Mode, Explore Mode, Grow a New Interest, and People Like You. The people on the last page are simulated from the student's own likes; they are not real users.
- **Challenge Mode:** students pick a character whose recommendations are broken and fix them.

The app has no login and does not collect or save any student data. Which pages a student has finished is kept only in their own browser.

## [Live Demo](https://banditexplorer.pythonanywhere.com/)

### What's New in the 2026 Version? (ongoing)

This version is under active development with guidance from Prof. Dave Touretzky. Updates include:

- Removed the login page; the app no longer collects or saves student data
- Added the Guided Practice section, where students build their own profile and get recommendations
- Added sliders that set how many recommendations come from exploring vs exploiting, and from content-based vs collaborative filtering
- Each recommendation shows where its score comes from, including which similar person it came from
- Replaced traditional bar graphs with stacked visualizations to better illustrate how the AI splits its 100% "decision-making budget"
- Moved the exploration control from individual cards to a global dashboard, providing students with greater agency over the algorithm's strategy.
- Added similarity score: Integrated real-time "match" scores for every recommendation to help students understand the mathematical logic behind tag-based suggestions.
- Displayed tags on every video card, allowing students to see the specific features (tags) the AI is using to calculate matches.
- Added a Dislike Button to introduce the concept of negative signals, showing how modern algorithms learn to actively avoid content, not just find favorites.
- Added the history of user actions that uses actual video thumbnails and "Like/Dislike" status icons.
- Updated the tag visualization chart that uses green (like) and red (dislike) bars to show the mathematical "tug-of-war" for each tag weight.

## Running the app

The video files are in `static/videos/` (the file names are listed in `videos.json`). To run the app:

```
pip install flask
python app.py
```

## Publications

Results of a pilot study (summer 2025):

- **SIGCSE 2026:** Poster: [Interactive Tools for Middle School Students AI Literacy](https://dl.acm.org/doi/abs/10.1145/3770761.3777205)
- **ISEC 2026:** Full research paper (in press): Exploration and Exploitation: Supporting Middle Schoolers’ Reasoning about Recommender Systems

## Citation

```bibtex
@inproceedings{vahedian2026interactive,
  title={Interactive Tools for Middle School Students AI Literacy},
  author={Vahedian Movahed, Saniya and Thacker, Ian},
  booktitle={Proceedings of the 57th ACM Technical Symposium on Computer Science Education V. 2},
  pages={1565--1566},
  year={2026}
}
```
