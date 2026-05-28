from pathlib import Path

p = Path('C:/Users/DELL/OneDrive/Desktop/4th year/4th year/Fake Review Detecting/detecting_fake_review/review/views.py')
text = p.read_text(encoding='utf-8')

# Find the function start and remote_map
func_start = text.index('def _movie_poster_url(movie):')
remote_start = text.index('remote_map = {', func_start)

# Replace entire local_map with correct values
local_map_str = '''    local_map = {
        'Baaghi 3': 'images/Baaghi 3.jpg',
        'Angrezi Medium': 'images/Angrezi-Medium-1-165x212.jpg',
        'Bhaagh Milkha Bhaagh': 'images/Bhaagh Milkha Bhaagh.jpg',
        'Bahubali 2': 'images/Bahubali 2.jpg',
        'Kaabil': 'images/kaabil.jpg',
        'Ghajini': 'images/Ghajini_Hindi.jpg',
        'Dabangg 3': 'images/Dabangg 3.jpg',
        'Kabir Singh': 'images/Kabir Singh.jpg',
        'Rustom': 'images/Rustom.jpg',
        'Sanju': 'images/Sanju.jpg',
        'Sholay': 'images/Sholay.jpg',
    }

    '''

# Find where local_map starts
local_start = text.index('local_map = {', func_start)
# Find where it ends (before remote_map)
local_end = remote_start

# Replace the block
text = text[:local_start] + local_map_str + text[local_end:]

p.write_text(text, encoding='utf-8')
print('Fixed views.py - local_map now maps to static image files')
