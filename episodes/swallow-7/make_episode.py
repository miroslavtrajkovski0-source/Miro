import json
def B(say, shot, emph=(), label=None, sfx=(), min_dur=0, speed=None, **kw):
    sc = {"type": "shot", "shot": "swallow." + shot if "." not in shot else shot, **kw}
    if label: sc["label"] = label
    b = {"say": say, "emph": list(emph), "scene": sc}
    if sfx: b["sfx"] = [list(x) for x in sfx]
    if min_dur: b["min_dur"] = min_dur
    if speed: b["speed"] = speed
    return b

SW = [[0.02, "whoosh"], [0.4, "gulp"]]
ch = []
# 1 gum
ch.append({"title": "1. Gum", "short": {"title": "What happens if you swallow gum?"},
 "topic": {"habit": "swallowing your gum", "fact": "swallowed gum leaves your body in a few days, not seven years", "object": "gum", "mass": True, "a_object": "gum", "verb": "swallow", "verb_past": "swallowed", "myth": "gum stays in your stomach for seven years", "stakes": "low", "first_action": "swallow"},
 "beats": [
  B("This is what happens if you swallow gum.", "gum.s1", ["swallow", "gum."], sfx=[[0.02,"chew"],[0.35,"pop"],[0.42,"gasp"],[0.52,"gulp"]], min_dur=5.4),
  B("It slides down your esophagus, and drops right into your stomach.", "gum.s2", ["esophagus,", "stomach."], label="Esophagus", sfx=[[0.86,"plop"]], min_dur=4.0),
  B("People say it stays there for seven years. So, let's check.", "inside", ["seven", "years."], place="stomach", item="gum", label="7 years?", sfx=[[0.1,"bubbles"]]),
  B("Stomach acid melts your food away, but gum is built to survive it.", "gum.s3", ["melts", "survive"], label="Stomach acid", sfx=[[0.05,"bubbles"],[0.5,"bubbles"]], min_dur=4.2),
  B("That's because gum base is made of rubbery stuff, kind of like the polymers in glue.", "inside", ["rubbery"], place="stomach", item="gum", label="Gum base", sfx=[[0.2,"bubbles"]], min_dur=4.6),
  B("Your stomach churns it for a few hours, then pushes it on into your intestines.", "xray", ["churns"], item="gum", mode="pass", person="a", label="Intestines", sfx=[[0.3,"squish"]], min_dur=4.6),
  B("Still, it doesn't get stuck. Your intestines squeeze it along, wave after wave.", "gum.s4", ["squeeze"], label="Intestines", sfx=[[0.0,"squish"],[0.333,"squish"],[0.666,"squish"]], min_dur=5.0),
  B("Only if you swallow a lot of gum at once can it clump up and block things. That's really rare.", "inside", ["lot", "rare."], place="gut", item="gum", label="Very rare", sfx=[[0.2,"squish"]], min_dur=4.8),
  B("A couple of days later, it comes out the other end. Totally harmless.", "gum.s5", ["harmless."], sfx=[[0.5,"flush"]]),
 ]})
# 2 seed
ch.append({"title": "2. Watermelon seed", "short": {"title": "What happens if you swallow a watermelon seed?"},
 "topic": {"fact": "a watermelon seed can't grow inside you", "object": "watermelon seed", "verb": "swallow", "verb_past": "swallowed", "myth": "a watermelon will grow in your stomach", "stakes": "low", "first_action": "swallow"},
 "beats": [
  B("Now, what if you swallow a watermelon seed?", "room", ["watermelon", "seed?"], item="seed", act="swallow", person="b", sfx=SW, min_dur=5.0),
  B("It slips down just like food, and lands in your stomach.", "xray", ["stomach."], item="seed", mode="travel", person="b", label="Esophagus", sfx=[[0.8,"plop"]], min_dur=4.2),
  B("Some people think a watermelon will start growing inside you.", "inside", ["growing"], place="stomach", item="seed", fx="sprout", label="Myth", sfx=[[0.3,"whoosh"]], min_dur=4.6),
  B("But a seed needs sunlight, soil, and time. Your stomach has none of those.", "inside", ["sunlight,", "soil,", "none"], place="stomach", item="seed", fx="wither", label="No sunlight", sfx=[[0.3,"pop"]], min_dur=4.6),
  B("Fun fact: watermelon seeds are actually packed with protein and healthy fats.", "inside", ["protein"], place="stomach", item="seed", label="Protein", sfx=[[0.2,"bubbles"]], min_dur=4.6),
  B("Your gut muscles squeeze it along, just like the rest of your lunch.", "xray", ["squeeze"], item="seed", mode="pass", person="b", label="Intestines", sfx=[[0.3,"squish"]], min_dur=4.6),
  B("Its tough shell keeps it whole, so it just rides along with everything else.", "inside", ["whole,"], place="gut", item="seed", label="Intestines", sfx=[[0.0,"squish"],[0.5,"squish"]], min_dur=4.6),
  B("A day or two later, it's out. No watermelon. No problem.", "room", ["No", "problem."], act="relief", person="b", sfx=[[0.3,"ding"]]),
  B("Some people even roast watermelon seeds and eat them as a snack.", "lineup", ["snack."], fx="none", min_dur=4.0),
 ]})
# 3 bug
ch.append({"title": "3. A bug", "short": {"title": "What happens if you swallow a bug?"},
 "topic": {"fact": "you've probably eaten bug parts in your food without knowing", "object": "bug", "verb": "swallow", "verb_past": "swallowed", "stakes": "low", "first_action": "swallow"},
 "beats": [
  B("Watch what happens when a bug flies into your mouth.", "room", ["fly"], act="yawn_bug", person="e", sfx=[[0.05,"whoosh"],[0.42,"gasp"],[0.55,"gulp"]], min_dur=5.4),
  B("It happens more than you'd think, like when you're biking with your mouth open.", "lineup", ["biking"], fx="none", min_dur=4.4),
  B("Gross, right? But your body handles it like any other snack.", "xray", ["snack."], item="bug", mode="travel", person="e", sfx=[[0.8,"plop"]], min_dur=4.2),
  B("Your stomach acid is strong enough to break it down completely.", "inside", ["completely."], place="stomach", item="bug", fx="digest_bug", label="Stomach acid", sfx=[[0.1,"bubbles"],[0.5,"bubbles"]], min_dur=4.6),
  B("In fact, a bug is mostly protein. Billions of people eat insects on purpose.", "inside", ["protein.", "purpose."], place="stomach", item="bug", fx="digest_bug", label="Protein", sfx=[[0.2,"bubbles"]], min_dur=4.6),
  B("Only its hard outer shell is tough to digest. That part is made of chitin.", "inside", ["chitin."], place="gut", item="bug", label="Chitin", sfx=[[0.2,"squish"]], min_dur=4.6),
  B("Those bits just ride through your gut and leave with everything else.", "xray", ["leave"], item="bug", mode="pass", person="e", label="Intestines", sfx=[[0.3,"squish"]], min_dur=4.4),
  B("So unless you're allergic, it's totally fine. Just a little extra protein.", "room", ["fine."], act="relief", person="e", sfx=[[0.4,"ding"]]),
  B("And no, you don't swallow eight spiders a year in your sleep. That one's a myth.", "room", ["myth."], act="relief", person="b"),
 ]})
# 4 coin
ch.append({"title": "4. A coin", "short": {"title": "What happens if you swallow a coin?"},
 "topic": {"bad_outcome": "get a coin stuck in your throat", "fact": "doctors can see a swallowed coin on an X-ray", "object": "coin", "verb": "swallow", "verb_past": "swallowed", "stakes": "medium", "first_action": "swallow"},
 "beats": [
  B("Now, a coin. What happens if you swallow one?", "room", ["coin."], item="coin", act="swallow", person="c", sfx=SW, min_dur=5.0),
  B("Kids swallow coins more than almost anything else.", "lineup", ["coins"], fx="none", min_dur=4.0),
  B("Coins are flat and smooth, so they usually slide down without a problem.", "xray", ["flat", "smooth,"], item="coin", mode="travel", person="c", label="Esophagus", sfx=[[0.8,"plop"]], min_dur=4.4),
  B("Doctors can find it easily, because metal lights up bright on an X-ray.", "xray", ["bright"], item="coin", mode="hold", person="c", label="X-ray", sfx=[[0.2,"ding"]], min_dur=4.4),
  B("Most coins pass through your gut in about a week.", "inside", ["week."], place="gut", item="coin", label="Intestines", sfx=[[0.0,"squish"],[0.5,"squish"]], min_dur=4.4),
  B("Your stomach acid can't dissolve a metal coin, so it stays in one piece.", "inside", ["one", "piece."], place="stomach", item="coin", label="Stomach acid", sfx=[[0.2,"bubbles"]], min_dur=4.6),
  B("Doctors usually just wait, and check its progress with another X-ray.", "xray", ["wait,"], item="coin", mode="pass", person="c", label="X-ray", sfx=[[0.3,"squish"]], min_dur=4.6),
  B("But sometimes a coin gets stuck in the esophagus, especially in little kids.", "xray", ["stuck", "kids."], item="coin", mode="stuck", person="c", label="Stuck!", sfx=[[0.35,"gulp"]], min_dur=4.6),
  B("So if it hurts to swallow, or you start drooling, see a doctor.", "room", ["doctor."], act="worry", person="c"),
 ]})
# 5 fish bone
ch.append({"title": "5. A fish bone", "short": {"title": "What happens if you swallow a fish bone?"},
 "topic": {"bad_outcome": "get a fish bone stuck in your throat", "mistake": "trying to push a fish bone down with bread", "object": "fish bone", "verb": "swallow", "verb_past": "swallowed", "stakes": "medium", "first_action": "swallow"},
 "beats": [
  B("What if you swallow a fish bone?", "room", ["fish", "bone?"], item="bone", act="swallow", person="d", sfx=SW, min_dur=5.0),
  B("Fish bones are thin and sharp, and that's exactly what makes them tricky.", "lineup", ["sharp,"], fx="none", min_dur=4.2),
  B("Most small bones go down with your food, and stomach acid softens them.", "xray", ["softens"], item="bone", mode="travel", person="d", label="Stomach", sfx=[[0.8,"plop"]], min_dur=4.4),
  B("In a few hours, the acid can make a small fish bone soft and bendy.", "inside", ["soft"], place="stomach", item="bone", label="Stomach acid", sfx=[[0.2,"bubbles"]], min_dur=4.6),
  B("Then it moves on through your gut, usually without you ever noticing.", "inside", ["noticing."], place="gut", item="bone", label="Intestines", sfx=[[0.2,"squish"]], min_dur=4.6),
  B("But a sharp one can poke into your throat and get stuck there.", "inside", ["poke", "stuck"], place="eso", item="bone", fx="scratch", label="Throat", sfx=[[0.3,"squish"]], min_dur=4.4),
  B("That's why it feels like something is scratching every time you swallow.", "xray", ["scratching"], item="bone", mode="stuck", person="d", label="Stuck!", sfx=[[0.4,"gulp"]], min_dur=4.4),
  B("If that feeling doesn't go away, a doctor can pull it out in minutes.", "room", ["minutes."], act="worry", person="d"),
  B("Tip: eat fish slowly, and check each bite for bones.", "room", ["slowly,"], act="relief", person="d"),
 ]})
# 6 magnets
ch.append({"title": "6. Two magnets", "short": {"title": "What happens if you swallow two magnets?"},
 "topic": {"bad_outcome": "tear holes in your gut with two tiny magnets", "impossible": "Two tiny magnets can pinch a hole through your gut", "object": "magnet", "verb": "swallow", "verb_past": "swallowed", "stakes": "high", "first_action": "swallow"},
 "beats": [
  B("Never swallow two magnets. Here's why.", "room", ["two", "magnets."], item="magnet", act="swallow", person="a", sfx=SW, min_dur=5.2),
  B("One magnet can pass like a coin. But two go down one after the other, and end up in different loops of your gut.", "xray", ["two", "loops"], item="magnet", mode="two", person="a", label="Intestines", sfx=[[0.25,"plop"],[0.55,"plop"]], min_dur=5.4),
  B("Then they find each other, right through your intestine walls.", "xray", ["through"], item="magnet", mode="two", person="a", label="Snap!", sfx=[[0.76,"pop"]], min_dur=4.4),
  B("And once they snap together, they won't let go.", "xray", ["snap"], item="magnet", mode="hold", person="a", label="Stuck together", sfx=[[0.2,"pop"]], min_dur=4.2),
  B("Your gut keeps squeezing, but the magnets hold on, squeezing the walls tighter and tighter.", "inside", ["tighter"], place="gut", item="magnet", label="Squeeze", sfx=[[0.1,"squish"],[0.5,"squish"]], min_dur=4.8),
  B("The walls get pinched between them, and that pressure can tear holes in your gut.", "inside", ["pinched", "holes"], place="gut", item="magnet", label="Pinched walls", sfx=[[0.1,"squish"],[0.5,"squish"]], min_dur=4.8),
  B("That's an emergency, and it often means surgery.", "room", ["emergency,", "surgery."], act="pain", person="a"),
  B("Doctors use an X-ray to find them, and they often have to take them out fast.", "xray", ["fast."], item="magnet", mode="hold", person="a", label="X-ray", min_dur=4.4),
  B("So keep tiny magnets away from little kids. They look just like candy.", "lineup", ["kids."], fx="danger", min_dur=4.2),
 ]})
# 7 battery
ch.append({"title": "7. A button battery", "short": {"title": "What happens if you swallow a button battery?"},
 "topic": {"habit": "leaving button batteries where kids can reach them", "bad_outcome": "burn a hole in your throat in two hours", "fact": "a button battery can burn through your throat in two hours", "object": "button battery", "verb": "swallow", "verb_past": "swallowed", "stakes": "high", "clock": "two hours", "first_action": "swallow"},
 "beats": [
  B("Never swallow a button battery. Here's why.", "room", ["button", "battery."], item="battery", act="swallow", person="e", sfx=SW, min_dur=5.0),
  B("They're in remotes, watches, and toys, and they're shiny, so kids love them.", "lineup", ["shiny,"], fx="none", min_dur=4.2),
  B("It's the most dangerous thing on this list, because it can get stuck in your esophagus.", "xray", ["stuck"], item="battery", mode="stuck", person="e", label="Esophagus", sfx=[[0.35,"gulp"]], min_dur=4.4),
  B("There, it touches the wet lining, and an electric current starts flowing.", "inside", ["electric", "current"], place="eso", item="battery", fx="current", label="Electric current", sfx=[[0.2,"bubbles"]], min_dur=4.6),
  B("That current makes a chemical that burns through the tissue, in as little as two hours.", "inside", ["burns", "two", "hours."], place="eso", item="battery", fx="burn", label="Chemical burn", sfx=[[0.1,"bubbles"],[0.6,"bubbles"]], min_dur=5.0),
  B("It's a lot like the stuff in drain cleaner, and it keeps going until the battery is removed.", "inside", ["drain", "cleaner,"], place="eso", item="battery", fx="burn", label="Like drain cleaner", sfx=[[0.3,"bubbles"]], min_dur=4.8),
  B("So if anyone swallows one, especially a kid, go to the emergency room right away.", "room", ["emergency", "room"], act="worry", person="e"),
 ]})
hook = [
  B("Seven things you could swallow by accident. Some are totally harmless,", "lineup", ["harmless,"], fx="danger", sfx=[[0.05,"whoosh"]], min_dur=4.2),
  B("and one of them can burn a hole in you in just two hours.", "lineup", ["two", "hours."], fx="danger", sfx=[[0.6,"pop"]], min_dur=3.6),
  B("Let's go from harmless, to emergency.", "lineup", ["emergency."], fx="danger", min_dur=4.0),
]
outro = B("So: gum, seeds, and bugs are no big deal. Coins and bones, keep an eye on them. But magnets and batteries are emergencies.", "lineup", ["emergencies."], fx="danger", sfx=[[0.1,"ding"]], min_dur=7.0)
ch[-1]["beats"].append(outro)
ch[-1]["beats"].append(B("Which one surprised you the most? Tell me in the comments.", "room", ["most?"], act="relief", person="a", sfx=[[0.3,"ding"]], min_dur=5.0))
ep = {
 "id": "swallow-7", "title": "What Happens If You Swallow These 7 Things?",
 "voice": "preset:cb_default_hype", "pitch": 2.0, "speed": 0.93, "lang": "en-us",
 "pauses": {"sentence": 0.26, "clause": 0.07}, "quality": "final",
 "music": {"bpm": 104, "key": "C", "mood": "playful", "seed": 3, "volume": 0.2},
 "topic": {"fact": "some things you swallow are harmless, and one can burn through you", "object": "7 things", "mass": True, "a_object": "these 7 things", "verb": "swallow", "verb_past": "swallowed", "stakes": "high"},
 "thumbnail_text": ["2 HOURS?!", "DON'T SWALLOW"],
 "hook": hook,
 "upload": {"title": "What Happens If You Swallow These 7 Things?",
            "description": "Gum, a watermelon seed, a bug, a coin, a fish bone, two magnets and a button battery: what each one does inside your body, from totally harmless to a real emergency. This video is for curiosity, not medical advice - if someone swallows a magnet or a battery, go to the emergency room right away.",
            "tags": ["what happens if", "human body", "swallow", "3d animation", "science", "digestion"]},
 "chapters": ch,
}
json.dump(ep, open("episodes/swallow-7/episode.json", "w"), indent=1)
print(sum(len(c["beats"]) for c in ch) + len(hook), "beats")
