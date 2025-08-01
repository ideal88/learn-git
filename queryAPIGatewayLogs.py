import boto3
import time
from datetime import datetime, timedelta
from collections import Counter

def start_query(logs_client, log_group_name, query_string, start_time, end_time):
    """
    Initiates a CloudWatch Logs Insights query [[1]]
    """
    response = logs_client.start_query(
        logGroupName=log_group_name,
        startTime=start_time,
        endTime=end_time,
        queryString=query_string
    )
    return response['queryId']

def get_query_results(logs_client, query_id):
    """
    Waits for and retrieves query results [[2]]
    """
    while True:
        response = logs_client.get_query_results(queryId=query_id)
        if response['status'] in ['Complete', 'Failed', 'Cancelled', 'Timeout', 'Unknown']:
            return response['results']
        time.sleep(1)

def main():
    # Initialize CloudWatch Logs client
    logs_client = boto3.client('logs')
    log_group_name = '/aws/apigateway/your-api-name'  # Replace with your log group
    
    # Calculate time range (last 24 hours)
    end_time = int(datetime.now().timestamp())
    start_time = int((datetime.now() - timedelta(hours=24)).timestamp())
    
    # First query to get all 401 requests
    query_401 = """
    fields @timestamp, @message
    | filter @message like "Method completed with status: 401"
    | parse @message "(*)" as requestId
    | display requestId, @timestamp
    | sort @timestamp desc
    """
    
    print("Starting first query to find 401 status requests...")
    query_id = start_query(logs_client, log_group_name, query_401, start_time, end_time)
    results_401 = get_query_results(logs_client, query_id)
    
    # Store IP addresses and their counts
    ip_counts = Counter()
    
    # Process each request ID
    for result in results_401:
        request_id = None
        for field in result:
            if field['field'] == 'requestId':
                request_id = field['value']
                break
                
        if request_id:
            # Second query to get IP address for each request ID
            ip_query = f"""
            fields @timestamp, @message
            | filter @message like "{request_id}" and @message like "Method request headers"
            | parse @message '"X-Forwarded-For":"*",' as ip_address
            | display @timestamp, ip_address
            """
            
            print(f"Querying IP address for request ID: {request_id}")
            ip_query_id = start_query(logs_client, log_group_name, ip_query, start_time, end_time)
            ip_results = get_query_results(logs_client, ip_query_id)
            
            # Extract IP address from results
            for ip_result in ip_results:
                for field in ip_result:
                    if field['field'] == 'ip_address':
                        ip_counts[field['value']] += 1
    
    # Print results
    print("\nResults Summary:")
    print("---------------")
    for ip, count in ip_counts.most_common():
        print(f"IP Address: {ip} - Count: {count}")
    print(f"Total unique IPs found: {len(ip_counts)}")

if __name__ == "__main__":
    main()
