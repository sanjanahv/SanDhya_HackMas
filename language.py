"""Small CPU sentence encoder and trained domain-specific intent head."""
import numpy as np,onnxruntime as ort,json,re,functools
from tokenizers import Tokenizer
from pathlib import Path
base=Path("models/language")
tok=Tokenizer.from_file(str(base/"tokenizer.json"))
tok.enable_truncation(max_length=96)
tok.enable_padding(pad_id=0,pad_token="[PAD]")
opts=ort.SessionOptions()
opts.intra_op_num_threads=2
opts.enable_cpu_mem_arena=False
net=None
import threading
guard=threading.RLock()
def encode(texts):
  global net
  with guard:
   if net is None:
    from model_assets import verify_file
    net=ort.InferenceSession(verify_file('language/model_quantized.onnx'),opts,providers=['CPUExecutionProvider'])
   vectors=[]
   for text in texts:
    data=tok.encode_batch([text])
    x=np.asarray([v.ids for v in data],dtype=np.int64)
    mask=np.asarray([v.attention_mask for v in data],dtype=np.int64)
    h=net.run(None,dict(input_ids=x,attention_mask=mask,token_type_ids=np.zeros_like(mask)))[0]
    vec=(h*mask[:,:,None]).sum(axis=1)
    vectors.append((vec/np.linalg.norm(vec,axis=1,keepdims=True))[0])
   return np.asarray(vectors)
def train():
 corpus={
 'status':"what is the status of NAME's plot|is NAME interested|who is confirmed|which plots did NAME reject|client status for NAME|has NAME made a decision|what happened with NAME's property|is this one sold|which clients are still deciding|has NAME agreed to go ahead|how many plots are available|is NAME's land still reserved|what stage is NAME at|what's happening with NAME|who bought this property|where do we stand with NAME|did NAME drop out|how many buyers said no",
 'details':"how do I reach NAME|show NAME's number|what is NAME's email|contact information|who is NAME|phone number for NAME|address of this plot|where is NAME's property|what is the size of this site|which sites belong to NAME|who is linked to BDA 17|tell me about NAME|who else is interested in this site|how many clients do I have|which locality is it in|how big is the land|list the parcels in Kengeri",
 'notes':"what did NAME want|what are NAME's requirements|what did we discuss|read my notes on NAME|what did NAME say|show comments from my last visit|summarise the discussion|list NAME's preferences|what did I write about NAME|what was discussed at our last appointment|what kind of site does NAME want|any feedback from NAME|what matters to NAME",
 'meetings':"when is NAME's appointment|did NAME attend the meeting|meeting history of NAME|what was the meeting outcome|follow up with NAME when|how did our last meeting go|are we meeting NAME again|which meetings are done|pending visits|show completed meetings|when did we last see NAME|what time is the call|did the visit happen|which appointments still need an outcome|last time I spoke to NAME|who is coming to the site visit",
 'agenda':"what is on my calendar|what do I have on tomorrow|any updates to my schedule|show my agenda|what's next|am I free today|do I have plans on Friday|list my appointments this week|what meetings changed|when am I busy|what happened to my schedule|what's lined up tomorrow|what does my day look like|do I have anything coming up|how many calls are booked|recent calendar updates|which events have been cancelled",
 'action':"set up a call with NAME|move my meeting to tomorrow|cancel the appointment with NAME|add a site visit on Friday|create a new event|postpone NAME's visit|reschedule the follow up|arrange a walkthrough|schedule a meeting with NAME tomorrow at 3 pm|book a slot for NAME|push my call to Monday|delete my next appointment|bring the visit forward|put a reminder on my calendar|change the time for NAME",
 'visual':"show me a picture of a plot|find images with a lamp post|show NAME's photos|a large tree beside a white house|which plot has a blue gate|what can you see in the image|red mud with coconut trees|compound wall and power pole|a site near a paved road|describe photo 5|what is in this photograph|who has the property with a fence|land next to a tall building|a car parked under a tree|bare earth|what colour is the building|show all pictures|is there a tree in photo 10|where was photo 8 taken|what is visible in the land photo|pull up the one beside a landmark|I remember seeing a crane near the lot|which client has the photo by the flyover|look for land overlooking a lake|find a vacant site behind a school|show NAME the one with a tin roof|look for a high rise in the background|the vacant lot with a truck and a hut|can you see a staircase in this picture|bring back the shot facing the temple|show the site with striped kerbstones|which picture shows a bulldozer"
 }
 corpus.update({
 'projects':"show the projects we finished|count construction projects delivered|how many developments were completed last month|what projects are still underway|show the completed project count|list the projects we have closed|what is our project progress|how many projects were delivered this week|completed construction projects yesterday|total number of finished developments|which projects did we wrap up this quarter|residential project completion report|show me project milestones|how many projects are done so far|completed real estate developments|tell me our projects completed in December",
 'directory':"show everyone in the client directory|list all buyers|show all the customers|give me the list of clients|who is in the client list|bring up the whole client directory|clients list|display all the leads|how many people are registered|show me all my contacts|list all my clients please|can I see all the buyers|count all clients|total client count",
 'completed':"count the appointments we finished|how many meetings did I complete today|list finished site visits|total meetings marked done|how many calls did we finish yesterday|show me visits with recorded outcomes|list appointments marked as completed|number of completed meetings last month|count all finished walkthroughs|which calls have been completed|how many appointments are done|show the meetings we wrapped up|tally the visits we completed|number of meetings finished on Friday"
 })
 corpus['details']=corpus['details'].replace('|how many clients do I have','')
 corpus['directory']+='|how many clients do I have'
 corpus['meetings']=corpus['meetings'].replace('|show completed meetings','')
 corpus['completed']+='|show completed meetings'
 corpus['status']+="|status for the buyer called NAME|tell me the current stage for NAME|what is the client status for NAME|check the decision of the client named NAME|where does the lead named NAME stand|what stage is the customer called NAME at|list clients by decision|which buyers have confirmed|show customers who are still interested|did the client NAME confirm"
 corpus['details']+="|show details for the client named NAME|look up a buyer called NAME|who has this land registered to them|identify the owner of this parcel|which customer is this plot assigned to"
 corpus['agenda']+="|show free time slots|where is there a gap in the schedule|do I have time for another visit|any availability on Monday|total number of events last week"
 corpus['meetings']+="|show my previous visits with NAME|did we have an in person meeting|show all visits to the project|when is the project meeting|appointments for the buyer named NAME"
 corpus['notes']+="|what did the buyer ask for|what are the needs of NAME|pull up the customer brief|what constraints did NAME mention|what did NAME ask us to look for"
 hold={
 'status':["has the buyer backed out","which land parcels are no longer on the market","what's the current position on Priya's property","is Anil going through with the deal","number of confirmed clients"],
 'details':["give me the mobile of Dev","how can I contact Sanjay","tell me where the lot is located","who owns this plot","site dimensions"],
 'notes':["any special requests from Sheetal","what were his priorities","what did we talk about","bring up the conversation notes","details of the discussion"],
 'meetings':["when was the previous face to face with Anil","is the appointment over","result of our walkthrough","which meetings are waiting for review","have I met Rahul before"],
 'agenda':["any openings this afternoon","what's planned for the weekend","who am I seeing on Thursday","changes to my diary","my schedule next month"],
 'action':["shift our session to Monday","organise a meeting for next week","remove the event scheduled for noon","make an appointment for Kishore","delay tomorrow's viewing"],
 'visual':["show properties surrounded by greenery","vacant field next to electric wires","a yellow bungalow behind a stone fence","get the shots of the property","does the photograph show a vehicle"]
 }
 hold.update({
 'projects':["how many projects did we complete last week","were any new developments delivered in March","what is the number of projects finished this year","which building projects have reached completion","how many projects got done yesterday","give me last quarter's project delivery figures","total projects signed off","have we finished any housing developments"],
 'directory':["can you pull up every client","how big is our customer list","let me see the entire buyer roster","give me a headcount of our clients","all registered customers","who are my clients","show every name in the database","how many leads do we have"],
 'completed':["how many meetings did we complete last week","how many site visits got done on Monday","what is the tally of completed calls","finished appointments for last Friday","have we wrapped up any visits","how many meetings have an outcome recorded","show all the walkthroughs that are done","count meetings we concluded in July"]
 })
 hold['status']+=["what is the status of the client named Dhyan","check buyer Neel Joshi's stage","where does my customer Mira stand","how many clients have made a positive decision"]
 # Group all wording variants of a template together when selecting the ridge penalty.
 corpus['sales']="who bought our most recent plot|who was the earliest customer to purchase land|which buyer closed the last deal|when did the latest sale go through|list our last three sales|what site did we last sell|who did we sell to yesterday|number of sales last week|give me a timeline of site sales|what was the last property purchased|latest buyer name|last sale date|when did NAME buy a site|which site was purchased first|recent property transactions|who purchased BDA 22|give me the most recent buyer in Kengeri|what was our first deal|show the latest client to buy property|show sales made in September|how many sites have we sold this month|who did we sell the previous parcel to|when was the first plot sold|recently sold properties|who is the last person that bought from us|identify the purchaser for site 39|latest customer we sold land to|last customer to confirm a purchase|which buyers purchased plots last month"
 corpus['inventory']="how many plots do we have|available sites|how many sites have been sold|count our reserved plots|remaining unsold plots in Kengeri|what land is on the market|all sold properties|total available parcels|list occupied sites|show open plots|how many lots remain|available properties in SMV layout|list all the land in anjanapura|show property inventory|how many plots are still open|count sites by status|how many lots are reserved|show remaining stock"
 corpus['outcomes']="last client who rejected a site|who confirmed most recently|which customer needs another discussion|which lead turned us down last|who said no yesterday|which buyer wanted to continue the meeting|latest client decision|who was the first client to confirm|how many rejections were recorded this week|who agreed to another meeting last|show the last few client decisions|how many people confirmed yesterday|most recent rejected customer|last meeting marked continue meeting|latest positive decision|when did NAME reject the site|most recent approval by a buyer|whose decision was recorded last"
 corpus['unsupported']="what is the weather|predict the future price|give me total revenue|how much did we earn|what is the legal owner history|calculate stamp duty|who paid the booking amount|how many employees are there|what are the current loan rates|calculate the commission|what is my profit|when was this business founded|what is the market price of land|list the payments received|forecast next month sales|total money collected|what is the outstanding balance"
 corpus['details']=corpus['details'].replace('|list the parcels in Kengeri','')+"|get the telephone for NAME|tell me the owner of this property|whose land is this|who is the registered buyer|I need NAME mobile number|contact details of the client called NAME|where can I reach NAME by mail|which phone should I dial for NAME|read out the contact card of NAME|address for site 123|fetch the buyer called NAME|lookup NAME in contacts|what is the plot extent|tell me the location of BDA 12"
 corpus['status']=corpus['status'].replace('|how many plots are available','')+"|is NAME still considering this site|how far has NAME progressed|is my customer NAME confirmed|current status of the client called NAME|find out whether NAME is interested|show all pending customers|how many buyers are still in discussion|is NAME a confirmed client|update me on NAME status|who is still undecided|list the rejected leads"
 corpus['meetings']+="|when was our last in person visit|what happened at the viewing with NAME|review the result of my last appointment|show the previous discussion date|when did we meet NAME in person|when was our last conversation|are there any visits awaiting decisions|when was the latest call|how many meetings did we have last week|what is the next meeting with the client named NAME|last sit down with NAME|which client did I see most recently|when was my last meeting with a buyer"
 corpus['agenda']+="|when do I have a free slot|is there room on my calendar|do I have any gaps this evening|give me my availability|what time is open tomorrow|my day at a glance|is Saturday packed|what is on for next week|any time left on Monday|which dates are open|am I booked this morning"
 corpus['action']+="|create an appointment for NAME|fix a time to meet NAME|plan a site inspection with NAME|can you arrange an appointment for NAME|reserve a time on my calendar|move the discussion to Friday|put NAME down for Tuesday|set an appointment for Wednesday|call off the booking|move an event to 4 pm"
 corpus['visual']+="|find the photograph with a child holding a balloon|show plots with a blue tank|which photograph shows a school nearby|show land close to a bridge|find a picture with a yellow truck|what is behind the boundary wall|find the shot showing two tall towers|who has the site beside a bright red gate"
 corpus['notes']+="|summarize the feedback from NAME|what did the client ask us to change|what were NAME conditions|show the preferences from the last conversation|what were the buyers asking for|what kind of property did NAME mention"
 corpus['completed']+="|how many visits have we closed out|what calls did we wrap up last month|how many appointments have been concluded|count the meetings we have marked complete|any finished meetings yesterday"
 hold.update({
 'sales':["who was the last client We sold a site to","which customer took the newest plot we sold","name the person behind our latest purchase of land","who bought a site from us most recently","show my latest property deal","who was the buyer of the very first lot","what did we sell last Thursday","show the last two plot transactions","who acquired site 56","when was our previous land sale"],
 'inventory':["what is left in stock","number of sites marked sold","vacant parcels still available","show unsold properties","how many sites remain reserved","how many parcels do we manage","give me a breakdown of plot availability","all our sold lots"],
 'outcomes':["who most recently declined an offer","which customer said yes last","whose choice was logged most recently","show the newest rejection","who asked for a further meeting yesterday","how many confirmed on Friday","find the buyer who last turned down a plot","last lead that agreed to proceed"],
 'unsupported':["what is the brokerage fee","are there any unpaid invoices","who settled the deposit","how large was our turnover","can you estimate appreciation","what is the tax rate","how much cash did buyers pay","who is the company founder"]})
 # Additional paraphrases use the same grouped folds as the original corpus.
 extra={'status': 'check the progress of NAME|is NAME still on board|did NAME walk away|is NAME ready to close|who '
           'is on the fence|pull up NAME current standing|what stage has NAME reached|where are we with '
           'NAME|is NAME still keen|what is the latest on NAME|is NAME going ahead|which customers are on '
           'hold|has NAME ruled it out|what is the situation with NAME',
 'details': 'find my customer NAME|give me NAME contact info|who is the main client on this parcel|how many '
            'square meters does this measure|which buyer is attached to this site|give me property '
            'information|who is this land linked to|how large is site 54|open the file for NAME',
 'notes': 'what matters most to NAME|retrieve NAME requirements|what did we talk through with NAME|did NAME '
          'give any instructions|anything specific NAME mentioned|summarize NAME feedback|what was NAME '
          'looking for',
 'meetings': 'has NAME been to see the site|when do I catch up with NAME|anything lined up with NAME|how did '
             'the call end|what came of the inspection|did NAME visit us|which visit is pending a '
             'decision|most recent appointment result|have we seen NAME yet|what time did NAME come by|when '
             'did I last speak with NAME|any updates on that viewing',
 'completed': 'count calls that are over|give me completed visit numbers|how many appointments were finished '
              'yesterday|meetings successfully concluded|finished sessions in the previous week|how many '
              'visits did we end up making|number of visits signed off|show the closed meetings',
 'agenda': 'who is on my calendar for today|who is coming on Monday|what is lined up for Friday|how packed '
           'is my week|any cancellations in my schedule|anything moved around today|what is pencilled in for '
           'tomorrow|what is coming up next week',
 'outcomes': 'most recent buyer to say yes|show me last week s client decisions|who backed out last '
             'night|last person who wanted a second viewing|first recorded decline|who wanted to keep the '
             'conversation going last time|who was the latest to drop out|which leads agreed yesterday|who '
             'gave us the last green light',
 'inventory': 'what can we still sell|quantity of land parcels in inventory|pull up sold inventory|list our '
              'sold sites|show remaining sites|display the available land|how much stock remains|any unsold '
              'sites on our books|what is still for sale|total parcels under management',
 'sales': 'who was our last purchaser|give me our latest closing|who bought from us last|name of our newest '
          'buyer|which plot did we close most recently|who got the first property|what changed hands '
          'yesterday|order the sales by date',
 'visual': 'pull up land where a dog is resting|the property with a swing and a mango tree|show me a shot of '
           'the site close to a bakery|was there a bicycle in the image|plot where kids were flying a '
           'kite|is there a bus stop visible|find a snapshot of a person holding an umbrella|retrieve the '
           'land image near a white arch|remember that vacant lot with flowers|locate the site next to a '
           'billboard|show a picture without any buildings|show me the plot that had a playground|picture '
           'showing a school in the distance|which property has a pond',
 'action': 'set a date with NAME|change the time of my call|drop the meeting with NAME|block time on '
           'Thursday|push the inspection to tomorrow|put a new visit on the calendar',
 'projects': 'how many developments are finished|show me ongoing projects|how many construction jobs were '
             'completed|what projects remain open|completed project list|show project handovers in April',
 'directory': 'give me the full customer directory|list our contact names|how many customers are '
              'registered|display all my prospects|number of people in our client book|show my entire '
              'contact list',
 'unsupported': 'show unpaid bills|company profit margin|what will land cost next year|what did that parcel '
                'cost|how much are the fees|how much capital came in|calculate sales tax|what was the '
                'selling price'}
 for key,phrases in extra.items():corpus[key]+="|"+phrases
 names=list(corpus)
 def normalize(q):
  return ' '.join(re.findall(r"[^\W_]+",q.casefold().replace("’","'").replace("'s"," ")))
 samples=[];y=[];seen={};folds=[]
 rng=np.random.default_rng(42)
 for i,k in enumerate(names):
  templates=corpus[k].split('|')
  for j,t in enumerate(templates):
   for pre,n in [('','the client'),('please ','Ravi'),('can you tell me ','Asha'),('I need to know ','Dev Patel'),('','Rohit Suresh'),('','Fatima'),('could you check ','Mia Fernandes'),('hey flowfiles ','Amit Rao')]:
    sample=normalize(pre+t.replace('NAME',n))
    if sample in seen:
     assert seen[sample]==k
     continue
    samples.append(sample);y.append(i);seen[sample]=k;folds.append(j%5)
 assert not set(samples).intersection(normalize(q) for qs in hold.values() for q in qs)
 x=np.vstack([encode(samples[i:i+16]) for i in range(0,len(samples),16)]).astype(float)
 y=np.array(y);folds=np.array(folds)
 def fit(x,y,penalty):
  return np.linalg.solve(x.T@x+penalty*np.eye(x.shape[1]),x.T@np.eye(len(names))[y])
 penalties=[.15,.45,1.5,4,10]
 cv={}
 for penalty in penalties:
  predictions=np.zeros_like(y)
  for fold in range(5):
   mask=folds!=fold
   predictions[~mask]=(x[~mask]@fit(x[mask],y[mask],penalty)).argmax(1)
  cv[penalty]=round(float(np.mean([np.mean(predictions[y==k]==k) for k in range(len(names))])),5)
 best=max(cv,key=cv.get)
 w=fit(x,y,best)
 np.savez(base/'intent.npz',w=w,names=names)
 report={'template_groups':sum(len(t.split('|')) for t in corpus.values()),'grouped_cv_balanced_accuracy':cv,'ridge':best,'examples':len(y),'held_out':sum(map(len,hold.values())),'per_class':{},'correct':0,'misses':[]}
 for k in names:
  report['per_class'][k]={'correct':0,'total':len(hold[k])}
  for q,v in zip(hold[k],encode([normalize(q) for q in hold[k]])):
   pred=names[int(np.argmax(v@w))]
   if pred==k:report['correct']+=1;report['per_class'][k]['correct']+=1
   else:report['misses'].append([q,k,pred])
 (base/'report.json').write_text(json.dumps(report,indent=2))
 print(report)
if __name__=='__main__':train()
else:
 with np.load(base/'intent.npz') as head: weights,names=head['w'],head['names']
 @functools.lru_cache(256)
 def predict(q):
  scores=encode([q])[0]@weights
  return str(names[scores.argmax()]),float(scores.max())
