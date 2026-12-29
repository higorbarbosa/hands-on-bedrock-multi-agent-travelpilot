"""Three Lambda functions share this source. Only Hotel may save a preference."""
import json
import boto3

def handler(event, context):
    op = event['function']
    args = {x['name']: x['value'] for x in event.get('parameters', [])}
    name = context.function_name.split('-')[-1]
    table = boto3.resource('dynamodb').Table('TravelPilot211')
    def read(key):
        return table.get_item(Key={'id':key}, ConsistentRead=True).get('Item',{}).get('value')
    if (name,op)==('Flight','flight'):
        result = read('GRU-SSA')
    elif (name,op)==('Hotel','hotel'):
        result = dict(options=read('SSA'), breakfastPreference=read('demo-01') or 'unset')
    elif (name,op)==('Hotel','remember'):
        value = args['breakfast'].lower()
        if value not in ('yes','no'):
            raise ValueError('Use yes or no')
        table.put_item(Item={'id':'demo-01','value':value})
        result = {'savedBreakfast':value}
    elif (name,op)==('Budget','calculate'):
        people,nights,fare,rate,limit = (int(args[k]) for k in ('people','nights','fare','rate','limit'))
        if not (1<=people<=2 and 1<=nights<=30 and fare==850 and rate in (380,460) and limit>=0):
            result={'error':'Check the quote inputs. One room, 1-2 guests, 1-30 nights.'}
        else:
            total=people*fare+rate*nights
            result={'BRL':total,'balance':limit-total,'fits':total<=limit}
    else:
        raise ValueError('Unknown operation')
    print(json.dumps({'tool':op,'result':result}))
    return {'messageVersion':'1.0','response':{'actionGroup':event['actionGroup'],
            'function':op,'functionResponse':{'responseBody':{'TEXT':{'body':json.dumps(result)}}}}}
