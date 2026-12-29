"""Single-profile training app. Never accept untrusted history in production."""
import boto3,json
from botocore.config import Config
config=Config(read_timeout=15,retries={'total_max_attempts':1})
bed=boto3.client('bedrock-runtime',config=config)
lam=boto3.client('lambda',config=config)
MODEL='amazon.nova-lite-v1:0'
def ask(instruction,text):
    r=bed.converse(modelId=MODEL,system=[{'text':instruction}],
        messages=[{'role':'user','content':[{'text':text}]}],
        inferenceConfig={'temperature':0,'maxTokens':240})
    answer=r['output']['message']['content'][0]['text']
    print('Model output',answer[:300])
    return json.loads(answer[answer.index('{'):answer.rindex('}')+1])

def handler(event,context):
    trace=[]
    question=event['question']
    session=event.get('session',{})
    def action(agent,op,**args):
        req={'actionGroup':agent+'Tools','function':op,'parameters':[{'name':k,'value':str(v)} for k,v in args.items()]}
        res=lam.invoke(FunctionName='TravelPilot211-'+agent,Payload=json.dumps(req).encode())
        if 'FunctionError' in res:raise ValueError('Tool failed')
        data=json.load(res['Payload'])['response']['functionResponse']['responseBody']['TEXT']['body']
        value=json.loads(data)
        trace.append({agent:value})
        print(agent,op,data)
        return value
    try:
        plan=ask("""Classify a single travel request. Output exactly ONE JSON object matching a case below, without extra text.
Flights or airfare only -> {"task":"flight"}
Hotel lookup only -> {"task":"hotel"}
Explicit request to save a preference -> {"task":"save"}
Trip budget or stay length change -> {"task":"quote","people":2,"nights":4,"limit":5000}
For quote only, extract the actual integers from the request. Fill missing values from previous if available. If insufficient data for a quote use {"task":"clarify"}. Flight, hotel and save do not need any other fields.""",json.dumps({'previous':session,'request':question}))
        task=plan['task']
        trace.append({'Supervisor':task})
        print('Supervisor',task)
        result={}
        if task in ('flight','quote'):
            fare=action('Flight','flight')
            f=ask('You are FlightAgent. Extract round-trip fare in BRL per person from this tool result. Return only JSON {"fare":integer}.',fare)
            if f['fare']!=850:raise ValueError('fare')
            result.update(f)
        if task=='save':
            if 'save' not in question.lower() or event.get('confirm') is not True:
                return {'status':'CONFIRM_REQUIRED','trace':trace}
            result.update(action('Hotel','remember',breakfast='yes'))
        if task in ('hotel','quote'):
            rooms=action('Hotel','hotel')
            h=ask('You are HotelAgent. If breakfastPreference equals yes, respond exactly with {"hotel":"Sol","rate":460}. For unset or no return {"hotel":"Mar","rate":380}. Return only one JSON object.',json.dumps(rooms))
            if (h['hotel'],h['rate'])!=(('Sol',460) if rooms['breakfastPreference']=='yes' else ('Mar',380)):raise ValueError('room')
            result.update(h)
        if task=='quote':
            session={k:int(plan[k]) for k in ('people','nights','limit')}
            numbers={**session,'fare':result['fare'],'rate':result['rate']}
            totals=action('Budget','calculate',**numbers)
            if 'error' in totals:raise ValueError('inputs')
            b=ask('You are BudgetAgent. Classify this verified calculation. Return only JSON {"status":"WITHIN_BUDGET"} when fits is true, otherwise {"status":"OVER_BUDGET"}.',json.dumps(totals))
            if b['status']!=('WITHIN_BUDGET' if totals['fits'] else 'OVER_BUDGET'):raise ValueError('status')
            result.update(totals,status=b['status'])
        if not result:raise ValueError('details')
        return {'result':result,'session':session,'trace':trace}
    except (KeyError,ValueError,TypeError,IndexError) as error:
        print('Review',type(error).__name__,str(error)[:80])
        return {'status':'REVIEW','trace':trace}
