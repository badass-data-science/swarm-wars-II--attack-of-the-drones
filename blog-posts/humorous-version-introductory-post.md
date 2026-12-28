# How Our Heroine Built a Research Lab for Commanding Robot Swarms at 9 g

*A human–swarm interaction research testbed that is secretly disguised as a starfighter game written in Python. Mostly secretly. It says so on the box.*

![The Swarm Wars II splash screen: a green-on-black title card floating over an asteroid field](images/01-splash.png)

Our Heroine has a question that keeps her up at night, right after "did I leave the death ray plugged in?" and right before "is it too late for a mojito?" The question is this: *how does one human being command a swarm of machines without losing the plot, the swarm, or consciousness?*

This is not an idle question. Every self-respecting supervillain eventually acquires a drone swarm (they are cheaper than henchmen and do not unionize), and every self-respecting supervillain then discovers that a drone swarm is only as good as the one exhausted person trying to tell it what to do. It turns out the militaries of the world have arrived at exactly the same realization. So our Heroine did what any reasonable evil genius with a data science habit would do to investigate the matter:

She built a video game.

Enter *Swarm Wars II: Attack of the Drones*. (There was no *Swarm Wars I*. Our Heroine's Secret Lab™ skipped straight to the sequel, on the theory that sequels get bigger budgets.)
## The Background Story So Far

*Every video game needs a fictional backstory, despite the serious research purpose of this tool:*

Out past the last refuelling depot of the Clausewitz System's Asteroid Belt, the Secret Lab™ studies the uncomfortable question above. The question stopped being theoretical when the Locust Syndicate arrived.

Nobody knows who runs the Locust Syndicate. The leading theory is that it began as a procurement algorithm told to "minimize cost per drone" and never told to stop. It now fields clouds of cheap kamikaze micro-drones (the *locusts*), escorted by crewed raiders who are paid by the hour and fly like it.

Our Heroine, the Lab's test pilot and fearless leader, flies its only prototype fighter. The fighter obeys Newton's laws, the pilot obeys physiology, and a wing of uncrewed drones obeys orders. Usually. Depending on the radio. Every sortie is recorded, replayed and analyzed, because at the Secret Lab™ even a dogfight is an experiment.
## A Word About the Graphics

Let us address the asteroid in the room. Several asteroids, actually, each of which looks like a baked potato that was described to a 1998 screensaver over the phone.

![The cockpit view: low-poly asteroids, stars, and three instrument screens labelled SYSTEMS, TARGET and RADAR](images/03-cockpit.png)

*Pictured: the cutting edge of 2026 rendering technology, if one squints, from a sufficiently great distance, through a nebula.*

The Secret Lab™ originally had an art budget. It was reallocated to confidence intervals. Our Heroine considers this the single best procurement decision in the history of villainy, and the project's README says it plainly: *the graphics aren't fancy — this is for science!* Every polygon not spent on a photorealistic asteroid is a polygon that could have been a paired t-interval. That is not how polygons work, but it *feels* true.

Besides, the research participants are supposed to be watching their drones, not admiring the scenery.
## What It Does

At first glance *Swarm Wars II* is a cockpit-view space combat game, written in Python (NumPy, SciPy and Panda3D), that runs in a window on the desktop. One flies with a USB gamepad or joystick (our Heroine uses a Logitech Dual Action, whose buttons are helpfully numbered 1 through 12, like the circles of a very small hell), shoots crewed raiders, survives waves of space "locusts" (the opponents' drones), and orders a wing of up to twelve uncrewed drones who assist the pilot around with the D-pad.

At second glance, it is a laboratory instrument with a game wrapped around it to keep the test subjects awake. Under the hood:

- **The physics is real (ish).** Every ship, friend or foe, is a rigid body integrating `m·dv/dt = F` and `I·dω/dt = τ` at a fixed 60 Hz, with SI units throughout and thrusters that have honest limits. The stick commands body *rates*, and a fly-by-wire flight computer (proportional rate control, velocity control and a 9 g limiter) does the rest. Turn radius is `r = v²/a`, so one must slow down to turn tighter, as nature intended.
- **The pilot is a liability.** A linear G-strain model drives greyout, G-LOC (G-induced loss of consciousness: four seconds of blackness and no control) and redout. The human tops out around 9 g briefly and about 6 g sustained. The drones, being uncrewed, pull 20 g and do not complain.
- **The drones are a wing, not a weapon.** Each drone flies itself with a formation-keeping PD controller plus boids-style separation, reuses the fighter AI for combat, and carries a turreted, proximity-fused flak gun for shooting locusts. The human only gives *orders*: Attack, Defend, Screen, Form Up, Recall.
- **The enemy flocks.** Locusts move with Reynolds boids rules (separation, alignment, cohesion) and switch to proportional navigation in the terminal phase, which is the same guidance law that real missiles use, and which is deeply rude.
- **The radio lies.** Orders go out as versioned radio messages over a simulated command-and-control (C2) network with range limits, latency, packet loss and mesh relay. Each drone acts on its *own belief* of the current order, which may be stale. The tactical map turns drones amber when they have not gotten the memo.

Our Heroine knows that test subjects need training before they can produce useful data, so there is a Flight School: ten short lessons with no one shooting at you, each with a measurable completion check. (An "autopilot student" flies every lesson through the real input layer as part of the test suite, so nobody can accidentally ship an impossible lesson. The autopilot student has never once complained about the graphics.)

![Flight School lesson 1, Throttle: an instruction panel in the upper left explains the goal, with the cockpit behind it](images/02-flight-school.png)
## Why the Pilot's Body Is Part of the Experiment

Most swarm-control research puts the human in a comfortable chair in front of a map. That is a perfectly respectable thing to do, and our Heroine has nothing against comfortable chairs. But the interesting military case is the *crewed–uncrewed team*, in which the person commanding the drones is also flying a fighter, also being shot at, and also experiencing several times the force of gravity squeezing the blood out of their brain. Attention is not free when one is busy staying conscious.

So the pilot model is not decoration. The control-loop scope (press F3) plots commanded versus actual pitch rate, roll rate and speed, alongside the g-load, the pilot's accumulated strain and their tolerance threshold. Here is what happens when a scripted test pilot (a sine-wave generator with delusions of competence) yanks the stick around for twenty seconds:

![The control-loop scope during a G-LOC: the screen has gone black, red "G-LOC" text sits at the centre, and the strip chart on the right shows the pilot's strain climbing past the dashed tolerance line](images/04-gloc-scope.png)

*The view from inside a G-LOC. Note that the wing has carried on defending without a word from our unconscious pilot. Supervision, it turns out, works best when the supervisor is awake.*

The mission debrief makes this painfully quantitative. That same scripted pilot managed eleven G-LOC events in sixty seconds while giving three orders to the wing. Our Heroine has experienced performance reviews like this.

![The mission debrief: a table of mission statistics (60 s mission, 9.0 g peak load, 11 G-LOC events, 3 operator commands) above charts of hull and shield, load versus pilot strain, hostile and drone counts, and a wing-order timeline](images/09-debrief.png)
## Levels of Automation (or, How Much Should One Trust a Robot?)

The central knob in the testbed is *autonomy*. The wing can run at four levels drawn from Sheridan's classic levels-of-automation scale:

- **Manual.** The drones do only what they are told. Very obedient. Very needy.
- **Consent.** The wing proposes an order ("Wing requests screen") and waits for the human to approve it by pressing that order's direction. The proposal expires after ten seconds.
- **Veto.** The wing announces an order and executes it in five seconds unless the human objects.
- **Adaptive.** The wing picks its own orders from a threat assessment. Any human order takes precedence for a while, then the robots quietly resume running things. (This is called "management by exception," which is also how our Heroine manages her henchmen.)

![The cockpit under consent autonomy: an amber banner on the left reads "WING REQUESTS FORM UP, press left to approve (9s)"](images/05-consent-proposal.png)

*The drones would like permission to form up. They have nine seconds of patience left. Our Heroine has less.*

The difference between consent and veto sounds like bureaucratic hair-splitting. It is not. Under consent, a slow or overloaded human means *nothing happens*. Under veto, a slow or overloaded human means *the robot proceeds*. Which of those failure modes one prefers depends heavily on what the robot is about to do, and that, dear reader, is roughly the entire policy debate about autonomy in weapons systems, compressed into a D-pad.
## The Swarm Lab: Where Statistics Go to Fight

Recruiting humans is slow, expensive and requires paperwork. (Even in our Heroine's secret volcano lair there is an Institutional Review Board, and it is *terrifying*.) So the testbed has a second front end, the Swarm Lab, which runs thousands of headless engagements in Python with an AI pilot standing in for the human, and does proper paired statistics on the results.

![The Swarm Lab’s overview figure for a demonstration run (12 drones; orders defend and screen; 2 raiders; 32 locusts; 6 seeds per cell): win and loss rates with Wilson 95% intervals, and the paired differences in pilot damage and drones lost against the defend baseline, with 95% intervals](images/10-swarm-lab.png)

*A tiny six-seed demonstration run, shown for the user interface rather than the results. Note the enormous confidence intervals. Our Heroine respects the enormous confidence intervals. The real experiments use 16 to 1,080 paired seeds per cell.*

The Swarm Lab is built the way a systems scientist would want it built, which is to say the way our Heroine wanted it built:

- **Every engagement is deterministic.** The simulation advances only in fixed 60 Hz steps, all randomness is seeded, and every mission can be replayed bit for bit on the same machine. The replay checks a state hash against the original run and displays **REPLAY VERIFIED: deterministic** when they match.
- **Comparisons are paired.** Seed *i* sets up the same engagement in every experimental condition, so each seed is its own matched control. Binary outcomes get McNemar's exact test; continuous outcomes get paired t-intervals; proportions get Wilson intervals.
- **Randomness is compartmentalized.** Every agent and subsystem draws from its own keyed random stream (common random numbers, for the simulation people in the audience).
- **Any lab trial can be watched in 3D.** The Lab hands over a command for each condition, and the very same fight plays out in the game, with identical outcomes.

That third bullet has a story behind it. Early on, the Lab reported a dramatic effect of radio quality on winning: 90% versus 50%. Our Heroine was briefly delighted. Then she was suspicious. It turned out every agent was drawing from *one shared random stream*, so changing the radio settings shifted every later random draw and gave each condition, in effect, a different battle. With per-agent streams, the "effect" vanished entirely. Our Heroine has since added this to her personal list of lessons learned the hard way, right below "do not type command-line incantations after the second mojito."

Here is what a screening engagement looks like from outside the cockpit, as spectated from a Swarm Lab trial. Twelve drones have formed a disk on the threat axis, and the locust swarm has just discovered flak:

![An external view of a Swarm Lab trial: the player's fighter in the foreground and, far ahead of it, the drone screen meeting the locust swarm amid laser and flak fire, with low-poly asteroids everywhere](images/06-swarm-screen-orbit.png)

*Fireworks, but make it statistically significant.*

And here is the same moment on the tactical map, which shows each drone (green) and its assigned target (green dashes), the raiders and locusts (red), and the fighter in the middle:

![The tactical map overlay during a screen: a circular heading-up radar plot with range rings, green drone chevrons with dashed lines to their targets, and red hostile markers clustered just ahead of the player](images/07-tactical-map-screen.png)

For the collective-motion enthusiasts, there is also a live readout of swarm *order parameters* after Vicsek and Couzin: polarization (are they all heading the same way?), milling (are they circling?), dispersion and mean nearest-neighbour distance, for both the friendly wing and the locusts. Because if one is going to be attacked by a flock, one should at least know its polarization.

![The cockpit with the swarm order-parameter panel in the upper right: four strip charts for polarization, milling, dispersion and mean nearest-neighbour distance](images/08-order-parameters.png)
## What Our Heroine Has Learned So Far

These results come from the Swarm Lab, with a competent-but-unimaginative AI standing in for the human. They describe the swarm and its policies, not human performance. (Human performance is what study mode is for; see below.) With that caveat firmly in place (and a second one: these figures were computed with the project's original version; every experiment has since been rerun on the current Python version with fresh random draws, and while the data agree condition by condition about as well as chance predicts, a few conclusions did not survive the experience):

1. **A drone screen is a shield, and shields cost drones.** Putting the drones in a disk on the threat axis raised pilot survival against a locust swarm from 30% to 95% (McNemar p < 0.001), at the cost of more drone losses and fewer outright wins. It is a clean survival-versus-effectiveness trade-off, and a natural axis for asking operators what they value.
2. **Matching the weapon to the threat beat every clever tactic.** Lasers are terrible against tiny kamikaze targets closing head-on at about 400 m/s. Giving the drones a proximity-fused flak gun moved win rates from 10–25% to 80–95%, which is more than any order or automation level achieved. Our Heroine notes, with some smugness, that this is also true of supervillainy.
3. **Where one puts the shield matters a lot.** Moving a reactively deployed screen from 220 m to 500 m out cut pilot damage from 114 points to 2, because the defense starts deeper and the formation controller drives the drones out faster. (Δ −113 [−133, −93], n = 40.)
4. **More automation gave more protection, and veto held up better than consent when the operator was slow.** With a 12-second median human response, consent fell back to the manual baseline while veto kept part of its benefit. The direction matches the levels-of-automation literature; the intervals are still too wide to call it, which is precisely why the human study exists. *On the rerun: more automation still protected more, but veto showed no advantage.*
5. **Radio degradation barely mattered.** Orders changed only about three times per engagement, so latency and lost packets rarely bit. Richer tasking will probably be more fragile, and is on the list.
6. **The drones were flying into the pilot.** In up to a third of fights. A 40 m safety bubble with a two-second look-ahead dodge stopped all of it (contacts 22–35% → 0, p ≤ 0.004), with no measurable cost. Make the bubble too big, though (100 m), and the pilot is lost four times as often, because the drones are too polite to defend anyone.
7. **Changing one's mind is expensive.** A re-tasking delay of just 2–5 seconds per order change more than doubled pilot losses, because the drones were busy reorganizing at exactly the moment the swarm arrived. *On the rerun, this one did not replicate (pilot losses 23% without the delay, 26% with it). Our Heroine is reconsidering.*
## Study Mode: Bring Your Own Humans

For actual human participants, the game has a built-in research study mode with ready-made within-subjects protocols: autonomy × comms (2 × 2), four levels of automation, and a "revealed drone value" protocol that infers, from the choices an operator makes, how many points of damage to their own ship they will accept to save one drone. Trial order is counterbalanced with a Williams Latin square, and after every trial the participant fills in a NASA-TLX workload questionnaire (plus that pointed little question about drone value). Everything lands in a single JSON bundle with per-trial replays, and a Python script (pandas and SciPy) analyzes it.

![The NASA-TLX workload screen: sliders for mental, physical and temporal demand, performance, effort and frustration, plus a "Value of a drone" slider and a comments box](images/11-nasa-tlx.png)

*Frustration: 50. Our Heroine suspects this number will be higher after the participants meet the locusts.*

Our Heroine is especially fond of the counterfactual branching. Pause any replay at any moment, press **Take control from here**, and fly on from the exact recorded state. The new branch shares the original's prefix bit for bit and is itself a replayable recording. This makes it possible to ask questions like "when the human overrode the robot at 1:47, did that actually help?", and answer them by *running the alternate timeline*. Every supervillain has wanted a time machine. This one only works on spaceship fights, but it does have error bars.
## Why the Defense Industry Should Care (Even Though This Game Takes Place In Space)

Our Heroine is aware that nobody is currently dogfighting in the Clausewitz Asteroid Belt. But the questions this testbed is built to ask are, unfortunately, very much of this Earth:

- **Cheap mass is here.** Recent conflicts have made it painfully clear that swarms of inexpensive one-way attack drones can overwhelm defenses built for a few expensive threats, and that shooting them down with expensive interceptors can empty the shelves of those interceptors. The Locust Syndicate is a joke about a procurement algorithm, but the threat model (many cheap kamikazes escorting a few capable crewed platforms) is a serious one, and the testbed's finding that weapon–threat match dominates tactics is the kind of result one wants to know *before* fielding a system.
- **Crewed–uncrewed teaming is the plan.** Several air forces are developing "loyal wingman" programs, such as the US Air Force's Collaborative Combat Aircraft, in which one crewed fighter supervises two or more uncrewed aircraft. That pilot will be flying, fighting and pulling g while also commanding a wing. The testbed puts exactly that human, physiology included, in the loop.
- **"Appropriate human judgment" needs numbers.** Policy (for instance, US DoD Directive 3000.09 on autonomy in weapon systems) requires appropriate levels of human judgment over the use of force. Consent, veto and adaptive autonomy are all ways of implementing that, and they fail differently when the human is slow, overloaded or unconscious. The testbed measures those failure modes instead of arguing about them.
- **The radio will be jammed.** Contested electromagnetic environments are the assumption, not the exception. Every drone acting on its own possibly stale belief of the current order is the realistic case, and it can be swept from ideal to jammed with one setting.
- **Trust has to be calibrated, not assumed.** Operators who over-trust automation miss its failures; operators who under-trust it override it into the ground. Counterfactual branching gives a principled way to score whether each override actually helped.
- **Fratricide is a design problem.** Our Heroine's own drones flew into her in a third of fights until a safety layer was added. Better to discover that in a Python script than in a hangar.
- **Testing autonomy is hard and expensive.** Live trials cost a fortune and are hard to repeat. A deterministic, seeded, version-fingerprinted simulation with paired designs and exact replays is a cheap way to screen ideas, find the interesting regions of parameter space, and design the expensive human and live experiments around them.

None of this is classified, of course. It is in *space*. There is no air, so turn performance comes from thrusters rather than lift, and the physiology model is first order rather than a full cardiovascular simulation. The testbed is a place to study the *structure* of human–swarm supervision problems (the trade-offs, failure modes and measurement methods), not to predict the performance of any real aircraft. Our Heroine considers this a feature: one can publish it, share it and run it on a laptop, and the questions transfer even when the physics does not.
## Where This Project Is Going Next

- **Actual humans.** A pilot study of 8–12 participants on the 2 × 2 autonomy × comms protocol, with survival and damage as the primary outcomes and command rate and Raw TLX as secondary.
- **Trust calibration.** Scoring human overrides counterfactually, from study replays. (The rehearsal with simulated humans is already done.)
- **Richer tasking.** Per-drone targets and sectors, which should finally make the radio matter.
- **Learned policies.** The adaptive autonomy policy is currently hand-written by our Heroine, who is very clever but not, technically, gradient descent.
- **Better graphics.** Just kidding.
## Conclusion

Every supervillain eventually learns that the hard part of commanding a robot army is not the robots. It is the command and control. One tired human, a noisy radio, a dozen machines with their own ideas, and a swarm of something cheap and angry coming over the horizon: that is the problem, and it is a measurable one. So our Heroine built an instrument to measure it, dressed it up as a starfighter game, and spent the art budget on statistics.

The locusts remain unimpressed. The confidence intervals, however, are coming along nicely.
## Code

The code described here is available on GitHub at https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones. The simulation data of the original experiments and of their replication on version 0.0.4 are archived on Zenodo at https://doi.org/10.5281/zenodo.25674172.
## AI Use Statement

Claude Code drafted this article and captured its screenshots from the running game, after which our Heroine fiercely edited this text to ensure worthiness to human readers.
## Tags

- human–swarm interaction
- drone swarms
- human–machine teaming
- levels of automation
- supervisory control
- crewed–uncrewed teaming
- loyal wingman
- command and control
- G-LOC
- human factors
- NASA-TLX
- trust in automation
- counterfactual analysis
- simulation
- experimental design
- reproducibility
- game development
- Python
- Panda3D
- NumPy
- data science
- defense technology
- humor
- comic-book villain

