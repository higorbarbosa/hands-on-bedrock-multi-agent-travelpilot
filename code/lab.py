"""Run from the extracted travelpilot folder in AWS CloudShell, us-east-1."""
from botocore.config import Config
import boto3, json, time, sys, pathlib, io, zipfile, uuid
P='TravelPilot211'
region='us-east-1'
assert boto3.Session().region_name==region, 'Choose N. Virginia'
iam,db,la,logs,sts=[boto3.client(k) for k in ['iam','dynamodb','lambda','logs','sts']]
account=sts.get_caller_identity()['Account']
file=pathlib.Path('lab-state.json')
state=json.loads(file.read_text()) if file.exists() else {'owner':account,'roles':{},'functions':{}}
assert state['owner']==account
def save():
    file.write_text(json.dumps(state))
def wait(fn,field,ready):
    for _ in range(90):
        x=fn()
        if x[field] in ready:return x
        if 'FAIL' in x[field]:raise RuntimeError(x.get('failureReasons',x[field]))
        time.sleep(3)
    raise TimeoutError(field)
def role(k,service,statements):
    if k in state['roles']:return state['roles'][k]
    stmt=dict(Effect='Allow',Principal={'Service':service+'.amazonaws.com'},Action='sts:AssumeRole')
    arn=iam.create_role(RoleName=P+k,AssumeRolePolicyDocument=json.dumps(dict(Version='2012-10-17',Statement=[stmt])))['Role']['Arn']
    state['roles'][k]=arn
    save()
    iam.put_role_policy(RoleName=P+k,PolicyName='Lab',PolicyDocument=json.dumps(dict(Version='2012-10-17',Statement=statements)))
    return arn
def allow(a,r):
    return dict(Effect='Allow',Action=a,Resource=r)
def setup():
    if not state.get('table'):
        db.create_table(TableName=P,AttributeDefinitions=[dict(AttributeName='id',AttributeType='S')],KeySchema=[dict(AttributeName='id',KeyType='HASH')],BillingMode='PAY_PER_REQUEST')
        state['table']=True
        save()
        db.get_waiter('table_exists').wait(TableName=P,WaiterConfig={'Delay':2})
        for key,val in [('GRU-SSA','GRU to SSA round trip BRL 850 per traveler'),('SSA','One room for up to two guests. Mar BRL 380 per night without breakfast. Sol BRL 460 per night with breakfast.')]:
            db.put_item(TableName=P,Item={'id':{'S':key},'value':{'S':val}})
    print(P,'| on demand | GRU-SSA + SSA')
    for k in specs:
        rights=[allow(['logs:CreateLogStream','logs:PutLogEvents'],f'arn:aws:logs:{region}:{account}:log-group:/aws/lambda/{P}-{k}:*')]
        if k!='Budget':
            rights.append(allow('dynamodb:GetItem',f'arn:aws:dynamodb:{region}:{account}:table/{P}'))
        if k=='Hotel':
            rights.append(dict(allow('dynamodb:PutItem',f'arn:aws:dynamodb:{region}:{account}:table/{P}'),Condition={'ForAllValues:StringEquals':{'dynamodb:LeadingKeys':['demo-01']}}))
        role(k,'lambda',rights)
    time.sleep(12)
    z=io.BytesIO()
    with zipfile.ZipFile(z,'w') as f:f.write('code/tool.py','tool.py')
    for k in specs:
        if k in state['functions']:continue
        n=P+'-'+k
        logs.create_log_group(logGroupName='/aws/lambda/'+n)
        state['log'+k]=True
        save()
        arn=la.create_function(FunctionName=n,Runtime='python3.13',Handler='tool.handler',Role=state['roles'][k],Timeout=10,Code={'ZipFile':z.getvalue()})['FunctionArn']
        state['functions'][k]=arn
        save()
        la.get_waiter('function_active_v2').wait(FunctionName=n)
        print(n,'| Active | Python 3.13')
specs=['Flight','Hotel','Budget']
def team():
    n=P+'-Supervisor'
    rights=[allow('bedrock:InvokeModel',f'arn:aws:bedrock:{region}::foundation-model/amazon.nova-lite-v1:0'),
        allow('lambda:InvokeFunction',list(state['functions'].values())),
        allow(['logs:CreateLogStream','logs:PutLogEvents'],f'arn:aws:logs:{region}:{account}:log-group:/aws/lambda/{n}:*')]
    arn=role('Planner','lambda',rights)
    time.sleep(12)
    z=io.BytesIO()
    with zipfile.ZipFile(z,'w') as f:f.write('code/supervisor.py','supervisor.py')
    if not state.get('logSupervisor'):
        logs.create_log_group(logGroupName='/aws/lambda/'+n)
        state['logSupervisor']=True
        save()
    state['functions']['Supervisor']=la.create_function(FunctionName=n,Runtime='python3.13',Handler='supervisor.handler',Role=arn,Timeout=90,MemorySize=256,Code={'ZipFile':z.getvalue()})['FunctionArn']
    save()
    la.get_waiter('function_active_v2').wait(FunctionName=n)
    print(n,'| Active | Nova Lite | Flight + Hotel + Budget')
questions=[
'What is the round-trip fare per person from Sao Paulo to Salvador? Flights only.',
'Quote Sao Paulo to Salvador for 2 people, 4 nights, one room, BRL 5000 total budget. Check flights and the cheapest hotel, then verify the total with Budget.',
'Keep all other details. What if we stay only 2 nights? Check the revised budget.',
'Please save my preference for hotel breakfast included for future visits.',
'Which hotel in Salvador matches my saved breakfast preference? Read my profile and show the nightly rate.',
'Quote Sao Paulo to Salvador for 2 people, 4 nights, one room, BRL 500 total budget. Use my saved breakfast preference and verify with Budget.']
def test(i):
    req={'question':questions[i-1]}
    if i==3:req['session']=state['previous']
    if i==4 and '--confirm' in sys.argv:req['confirm']=True
    print('Scenario',i,req)
    fn=boto3.client('lambda',config=Config(read_timeout=100,retries={'total_max_attempts':1}))
    r=fn.invoke(FunctionName=P+'-Supervisor',Payload=json.dumps(req).encode())
    data=json.load(r['Payload'])
    print('\nDecision and tools')
    for item in data.get('trace',[]):
        k,v=next(iter(item.items()))
        print(' ',k,'->',json.dumps(v,ensure_ascii=False))
    print('\nSession returned:',data.get('session',{}))
    print('Result:',data.get('result',data.get('status')))
    if i==2 and 'session' in data:
        state['previous']=data['session']
        save()
def cleanup():
    for fn in state['functions'].values():
        try:la.delete_function(FunctionName=fn)
        except la.exceptions.ResourceNotFoundException:pass
    for k in specs+['Supervisor']:
        if state.get('log'+k):
            try:logs.delete_log_group(logGroupName='/aws/lambda/'+P+'-'+k)
            except logs.exceptions.ResourceNotFoundException:pass
    if state.get('table'):
        try:db.delete_table(TableName=P)
        except db.exceptions.ResourceNotFoundException:pass
        db.get_waiter('table_not_exists').wait(TableName=P,WaiterConfig={'Delay':2})
    for k in state['roles']:
        try:iam.delete_role_policy(RoleName=P+k,PolicyName='Lab')
        except iam.exceptions.NoSuchEntityException:pass
        try:iam.delete_role(RoleName=P+k)
        except iam.exceptions.NoSuchEntityException:pass
    audit()
def audit():
    for label,client,op,key,field in [('Lambda',la,'list_functions','Functions','FunctionName'),('Tables',db,'list_tables','TableNames',None),('Roles',iam,'list_roles','Roles','RoleName'),('Logs',logs,'describe_log_groups','logGroups','logGroupName')]:
        pages=client.get_paginator(op).paginate() if client.can_paginate(op) else [getattr(client,op)()]
        found=[x for page in pages for x in page[key] if P in (x[field] if field else x)]
        print('TravelPilot211 |',label,'|',len(found))
if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='test':test(int(sys.argv[2]))
    else:{'audit':audit,'setup':setup,'team':team,'cleanup':cleanup}[mode]()
