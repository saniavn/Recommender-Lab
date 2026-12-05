# Recommender Lab 

#### Recommender Lab (previously Bandit Explorer) is an educational web application designed to teach middle school students how recommendation algorithms decide what content to show users. Students like and dislike videos and see how the recommender system uses those choices: matching the tags of videos they like (content-based filtering), balancing exploration (trying new things) and exploitation (showing what the user already likes), and using what similar people liked (collaborative filtering).

## [Live Demo](https://banditexplorer.pythonanywhere.com/)

### What's New in the 2026 Version? (ongoing)

This version is under active development with guidance from Prof. Dave Touretzky. Updates include improvments to:

- Redesigned the login page
- Replaced traditional bar graphs with stacked visualizations to better illustrate how the AI splits its 100% "decision-making budget"
- Moved the exploration control from individual cards to a global dashboard, providing students with greater agency over the algorithm's strategy.
- Added similarity score: Integrated real-time "match" scores for every recommendation to help students understand the mathematical logic behind tag-based suggestions.
- Displayed tags to every video card, allowing students to see the specific features (tags) the AI is using to calculate matches.
- Added a Dislike Button to introduce the concept of negative signals, showing how modern algorithms learn to actively avoid content, not just find favorites.
- Added the history of user actions that uses actual video thumbnails and "Like/Dislike" status icons.
- Updated the tag visualization chart that uses green (like) and red (dislike) bars to show the mathematical "tug-of-war" for each tag weight.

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


