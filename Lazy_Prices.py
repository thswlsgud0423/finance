import time
import requests
import pandas as pd
from bs4 import BeautifulSoup
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity

HEADERS = {"User-Agent": "thswlsgud0423@gmail.com"}

