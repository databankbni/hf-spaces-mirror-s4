from agents.email_agent import find_and_verify_email, _domain_catchall_cache

# Test domain cache shortcut (no API call)
_domain_catchall_cache['infosys.com'] = True
result = find_and_verify_email('Rajesh Kumar', 'Infosys', 'infosys.com')
print('Domain cache test:')
print('  email:     ', result['email'])
print('  status:    ', result['status'])
print('  confidence:', result['confidence'])
print('  source:    ', result['source'])
