"""One-off: append the long-tail employer frame extension.

Kept as a file (rather than run inline) so the sampling frame's provenance is
reproducible: this is the exact code that produced the fourth block in
data/raw/candidate_tokens_extra.txt.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS = """
1password abnormalsecurity acquia adaptavist addepar adjust affinity
agora aiven airbase airtable airwallex akeneo alation algolia alloy
alteryx amplitude anaplan anduril ansys anyscale aperture appfire appfolio
applovin appsflyer apollo apptio arcadia arize arkoselabs armis
articulate assembled asurion attentive automox avalara aviatrix axon
axonius babylist backblaze bandwidth benchling benepass benevity
betterup betterment bigid bill billtrust bitly bitpanda blend
blockdaemon bloomreach blueapron boldpenguin bolt bombas boomi boostup box
braintrust branch brandwatch brave braze bread brex brightcove brightwheel
built builder bumble bungalow buster cabify cadre calendly calm cameo canary
carbonhealth cardlytics carta caribou carvana casper castlight cato cedar
celigo census centrical certik chainalysis chargebee chargepoint chartboost
checkr chime chownow circle clari clarifai classdojo classpass clearcover
cleo clever clickhouse climatiq clipboardhealth close cloudbees cloudinary
cloudsmith cloudtrucks coalition cockroachlabs coda codecov cognitiv cohere
coinbase coinlist collibra color compass confluent connectly consensys
contentful contentsquare contrastsecurity convoy cora corelight coreweave
cortex coupa crossbeam crowdbotics crunchbase cultureamp curology cybercube
cyberhaven cymulate dandy dashlane datadog datafold datagrail dataiku
datarobot datavant deepgram degreed deliverr deputy descript dextr dialpad
digitalai digitalocean discord divvy dlocal docebo docker doconomy doordash
doppler doximity dremio drift dropbox druva duckduckgo duolingo dutchie
dynatrace earnin easypost eightfold elastic electricai elementor
elevenlabs eligible embark emburse enable enfusion enigma enterpret envoy
epicgames equinix esper esusu etsy everlaw everly evernote everquote
exabeam expel expensify extend eyeo fabric faire falcon fanatics fastly
fathom feedzai fetch fiddler figma filevine finaloop findigs finix
firebolt fireblocks firehydrant firstbase fivetran flatiron flexe flexport
flock flourish fluent flywire foodsmart forethought forge formlabs
formstack forter fossa foursquare fractal frame fresha freshpaint front
frontapp fullstory fundbox funnel gainsight galileo gamechanger garner
gather gecko gem genies gigwage gitbook github gitlab gladly glean glia
glossier gocardless godaddy gohighlevel gong goodleap goodnotes gopuff
grafana grammarly granular graphite greenlight gremlin grid groq grow
guideline gusto gympass handshake harness harvey hashicorp hatch headspace
healthie hearsay heap hebbia heidi helix hex hightouch hinge hippo hive
hologram homebase honey honeycomb hopin housecallpro hover hubspot hudl
humaans humaninterest hyperscience iceye ideogram ifit imply improbable
incident indigo infinitus influxdata inkeep innovaccer inovalon inscribe
insider insitro instabase instacart instructure integral intercom intersect
intuit invoca ironclad iterable ixl jasper jellyfish jerry jobber jumpcloud
justworks kandji karat kasa kayak keeper keeta kentik keychain khealth
kikoff kinsta kiavi klarna klaviyo knowbe4 kobalt kodiak kong komodo kraken
kubecost kumo kurtosis labelbox lacework lambda landis lark lattice
launchdarkly layerzero leandata leapfin ledger legalzoom lemonade lendbuzz
lever levelset lightmatter lightning limble linear linkfire liquidai litmus
livekit loadsmart locus logicgate logikcull loom lucid lumafield lumos lyra
machinify madhive magicschool mainstreet malwarebytes mambu mango manifold
marqeta mashgin matillion matterport maven medallia medely mediaocean
medium melio membersy memfault mercury mesh metabase metronome mews
microblink midi mindbody mineral minted mirantis miro mixpanel modal
modernhealth modernize mojo moloco momentive monarch monte moonpay moov
morningstar motive motorway movable moveworks mparticle multiverse mural
mutiny mux narvar navan nayya neo4j netlify neuralink newfront newrelic
nextdoor nexthealth nightfall nimble nirvana noibu nomad northbeam noteable
notion nova novo nowsta nubank nuna nuvocargo nylas oatly obsidian ocrolus
octopus odeko offerup okta olo omada omnipresent onehouse onfido onna ontic
opendoor openphone openspace opentable opsera optimizely orca ordergroove
orum osano oscar outreach outschool overjet owlet oyster pachyderm packsize
pagerduty paidy palmetto panther papaya paradigm parafin parsley pathai
pave paxos payabli payfit payhawk payscale peakon pear pendo pennylane
peoplely perceptyx persona personio petal phaidra phantom philo picnic
picsart pigment pilot pinecone pingcap pinwheel pipe pitch placer planet
planetscale plaid platformsh playvs plume podium postman postscript prefect
prenuvo primer printful privacera prodigy productboard productiv prolific
promise propel proscia proton provi pulley pulumi puppet pushpay pymetrics
qonto quantexa quantcast quickbase quicknode quill quizlet quora radar
rain rainforest ramp rapid7 rapyd raycast razorpay reachdesk readme
rebellion recharge recorded recurly redis reduct reforge regrow relativity
reliaquest remitly replicate replit reputation resend resilinc
restaurant365 retool reverb revinate revolut rewind rho ribbon ridgeline
ripple riskified rive roadie robinhood roblox rocket rockset roku rula
runway rutter safebase safegraph sagesure salsify samsara sana sardine
scalapay scribd scribe seatgeek secureframe securiti seesaw seismic
semgrep sendbird sentilink sentry serverless sezzle shef shield shipbob
shippo shipt shopmonkey side sidecar sift signifyd simplisafe sinch sisu
skedulo skillshare slice slope smartcat smartling smartsheet smile snappy
snowplow snyk socure socotra sofi solana sonar sonatype sourcegraph
spacelift sparkcognition speechify spekit spendesk spin splash split
spotdraft spotify spring sprinklr spruce squarespace stampli starburst
starship statsig stedi steadily stellar stitchfix storyblok strava
streamlit stripe strongdm subsplash substack sumup superhuman superside
supabase surfshark swan swapcard sweetgreen swiftly switchboard sword
sylvera symbotic synack synthesia sysdig tackle tailscale talkdesk
talkiatry tanium taskrabbit taxbit teachable teamshares tebra tecovas
teleport tempus tenable teya thanx thatch theorem thinkific thoropass
thoughtexchange thousandeyes thredup thumbtack tide tigera tinder tines
tipalti titan tock tomorrow tonal topsort torch tourial trace tracer
tradeshift transcarent transfix transmit travelperk treasure tremendous
trendyol tricentis trilogy trm truebill truelayer trueml trumid trunk
truv tulip tuple turing twilio twingate typeform uala uber udacity
uipath ultimate unacademy unbabel unbounce underdog unifi unify unit
unqork unstructured upbound upgrade upkeep uplight upstart upstash upwork
userlane userzoom vagaro valimail valon vanta varo vayner vectra veeva
vendr veriff verkada versa vervoe vetcove vial viam vimeo vinted virta
vise visier vitally voiceflow voltron vouch voxel vroom vultr wagestream
wagmo wander warby watershed waymo wealthfront weave webflow wefox
weights welbe wellhub whatnot whoop wisetack wistia wiz wonderschool
workato workboard workera workiva workos workrise worldcoin wrapbook
writer wunderkind xano xero xometry yassir yieldstreet yotpo yougov
yubico zapier zeal zebra zego zello zendesk zenefits zenput zepto
zesty zeta zetwerk zip zipline zocdoc zoominfo zowie zscaler zuora zwift
"""


def main():
    path = ROOT / "data" / "raw" / "candidate_tokens_extra.txt"
    current = path.read_text(encoding="utf-8")
    lines = ["", "# --- fourth frame extension (long tail of the Greenhouse/Ashby market) ---"]
    toks = TOKENS.split()
    for t in toks:
        lines.append(f"{t},frame_extension_longtail")
    path.write_text(current + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"appended {len(toks)} long-tail candidate tokens")


if __name__ == "__main__":
    main()
