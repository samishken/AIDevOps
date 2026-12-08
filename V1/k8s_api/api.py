import uvicorn
from fastapi import FastAPI

from kubernetes import client, config

config.load_kube_config()
core = client.CoreV1Api()  # Initialize the CoreV1Api client to interact with Kubernetes core resources
apps = client.AppsV1Api()  # Initialize the AppsV1Api client to interact with Kubernetes apps resources

app = FastAPI()

@app.get("/namespaces")
def list_namespaces():
    namespaces = core.list_namespace().items
    return {"namespaces": [ns.metadata.name for ns in namespaces]}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8003)








# v1 = client.CoreV1Api()
# print("Listing pods with their IPs:")
# ret = v1.list_pod_for_all_namespaces(watch=False)
# for i in ret.items:
#     print("%s\t%s\t%s" % (i.status.pod_ip, i.metadata.namespace, i.metadata.name))