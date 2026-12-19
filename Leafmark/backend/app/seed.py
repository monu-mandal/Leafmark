"""Original, short demonstration fiction. No third-party book text."""
import json
import uuid
from datetime import datetime, timezone
from .storage import db,objects
from .search import search

def now():
    return datetime.now(timezone.utc).isoformat()

BOOKS = [
 ("A Map of Rain","Mystery","rain",
  "A lost cartographer follows a mysterious trail of letters across snowy mountain passes, searching for a village erased from every map.",
  [("The impossible map","At the edge of the Himalayan village, Mira unfolded a map that should not have existed. Rain ran over its blank paper, revealing a silver line winding toward the snowy mountains. Her grandfather had drawn the same trail in his last letter. No one could explain why the mountain pass appeared only during a storm.\n\nShe packed a lantern, a notebook, and two days of bread. A mysterious journey through the frozen peaks lay ahead, but the map suggested the village was closer than anyone believed."),
   ("The valley beyond","Snow swallowed the trail before sunrise. Mira climbed until the wind became a whisper, following marks on stone that matched the letter. At the ridge, a valley opened below her: warm lights, chimneys, a bell. The village had never disappeared; the mapmakers simply had stopped looking. She wrote its name in ink that would never wash away.")]),
 ("A Second Sunrise","Adventure","second-sunrise",
  "Two young climbers begin a journey through snowy mountains, crossing a remote Himalayan pass before dawn as a blizzard and an unexpected discovery test their resolve.",
  [("Before the dawn","Tashi and Noor began the journey through the snowy mountains while the snowfields were still blue with night. They planned to cross the mountain pass before the rising sun melted the ice. Each step rang against the silence. Below them, clouds moved like rivers between the peaks.\n\nAt a frozen cairn they found a compass engraved with a stranger's initials, and a narrow path that did not appear on their map."),
   ("Above the clouds","When the blizzard came, they turned back from their original route and followed the cairns to safety. The sun rose a second time beyond the ridge as clouds broke apart. Neither had reached the summit, but both understood courage differently now.")]),
 ("The Blue Hour","Literary","blue-hour",
  "A painter returns to a quiet hill village and discovers the extraordinary beauty of ordinary evenings.",
  [("The window","Leena arrived just as the lamps came on. The village seemed washed in blue, the cool moment between the last daylight and night. Her mother's old studio stood at the corner, and the window held the same warm light she remembered.\n\nShe took a clean canvas from the cupboard. For years she had painted places she scarcely knew; tonight she decided to paint the view she had carried with her everywhere."),
   ("A small exhibition","Neighbors gathered in the studio on a chilly evening. They recognized the old blue door, the crooked roof, the teacups beside the window. A visitor asked Leena where she had traveled to see such colors. She smiled. All the colors had been here.")]),
 ("The Borrowed Sky","Fantasy","borrowed-sky",
  "A kite-maker discovers a thread connecting the night sky to a hidden kingdom floating above the hills.",
  [("The golden thread","Ishan was flying his last kite when the string turned to gold. Instead of falling, the kite drew him toward a palace above the clouds. Every star seemed tied to its towers with fine threads.\n\nA keeper greeted him and explained that the sky was lent to the village each night. One thread had broken, and the moon was slowly drifting away."),
   ("Where stars are sewn","Ishan repaired the thread with the same knot his grandmother taught him. When morning arrived, he woke beneath his kite tree. The sky was ordinary again, except for a tiny bright knot beside the moon.")]),
 ("Northbound","Travel","northbound",
  "An overnight train journey through pine forests brings five strangers together and changes their plans.",
  [("Platform six","A green train pulled into the station just as the rain began. Anika boarded with no destination beyond the last stop north. Across the aisle sat a teacher, a musician, and an elderly couple sharing oranges.\n\nAs the city faded into pine forests, strangers traded stories over tea. Each had left something behind, though none knew what waited at the end of the railway line."),
   ("The last stop","At the final station the passengers exchanged addresses and stepped into mountain air. Anika took out her notebook. The trip had been less about reaching the north than discovering that she could begin again anywhere.")]),
 ("The Quiet Stand","Sports","quiet-stand",
  "A reserve goalkeeper finally steps onto the field and learns that victory can mean more than the score.",
  [("Under the floodlights","The evening match was tied, and Rohan watched from the bench. He knew every cheer from the stand but had never heard his own name called. Then the coach turned toward him.\n\nHe pulled on his gloves and ran beneath the floodlights. A final shot came toward the goal, fast and low. Rohan remembered his hours of practice and stepped forward."),
   ("After the whistle","The game ended in a draw. Rohan expected disappointment but found his teammates laughing and cheering. He had kept them in the match. More importantly, he no longer felt like someone waiting for his real life to begin.")]),
 ("The Last Ferry","Mystery","ferry",
  "A ferry captain notices a passenger who appears only at the final crossing and leaves behind a mysterious brass key.",
  [("The crossing","Every night, Captain Dev carried the last passengers across the lake. One night a woman in a pale coat stepped aboard and paid with a coin older than the town. Before he could ask her name, fog wrapped the boat.\n\nAt the far pier, her seat was empty. A brass key stood upright on the bench."),
   ("The lock","The key fit a small box beneath the ferry office. Inside were photographs and letters from people whose stories the town had forgotten. Dev carried the box to the archive, knowing that some mysteries deserved to be remembered rather than solved.")]),
 ("Paper Moons","Science fiction","paper",
  "An apprentice engineer living in a lunar colony designs paper moons to help people remember Earth.",
  [("Lunar afternoon","Nadia had never touched an ocean, but she could draw one from her father's descriptions. The colony's artificial sky never changed. She folded sheets of recycled paper into tiny moons and tucked them beside the airlock windows.\n\nA visitor from Earth asked what she was building. Nadia said, 'A reminder that even a place far from home can become home.'"),
   ("Orbit of memories","Families began adding messages to the paper moons. A technician rigged a slow-moving display under the habitat ceiling. It was not a real night sky, but on the colony's anniversary, everyone gathered to watch it turn.")]),
 ("The Letter in Mirik","Fantasy","mirik",
  "Ayan carries a sealed letter through fog beside a quiet lake, where an unexpected companion reveals a secret.",
  [("Fog over Mirik","Ayan walked beside the lake with a sealed letter in his pocket. Fog drifted between the pines, and the lamp at the end of the walkway flickered. Kira was waiting beneath an umbrella, holding a folded note of her own.\n\nThe letters bore identical seals. Neither had opened theirs. When the fog cleared, a narrow bridge appeared where the water had always been."),
   ("Across the bridge","They crossed carefully. At the other end stood a post office with no clock and hundreds of undelivered letters. Ayan broke his seal and found a message from his younger self: keep going. Kira laughed, and the bridge led them home.")]),
 ("The Orchard at Midnight","Literary","orchard",
  "A schoolteacher returns to an abandoned orchard and uncovers the memories of her family.",
  [("Apples in the dark","Maya had forgotten how the orchard smelled after rain. She walked between trees her father had planted and found an old tin box beside the well. Photographs lay within it, each labeled with a date and a harvest.\n\nShe began restoring the orchard, one branch at a time."),
   ("Harvest","Children from the nearby school visited in autumn. Maya handed each a ripe apple and told them about the people who had planted the trees. In the orchard, memories had become something they could hold.")]),
]

def seed():
    for title,genre,style,description,chapters_raw in reversed(BOOKS):
        bid=str(uuid.uuid5(uuid.NAMESPACE_URL,"leafmark-demo:"+title))
        if db.one("SELECT id FROM books WHERE id=?",(bid,)):
            continue
        chapters=[{"title":t,"text":s} for t,s in chapters_raw]
        key=objects.put(json.dumps(chapters,ensure_ascii=False).encode())
        stamp=now()
        db.run("INSERT INTO books VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (bid,None,title,"Leafmark Editions",genre,description,key,None,style,"published",stamp,stamp,stamp))
