from waitress import serve
from queuesense.app import app

if __name__ == '__main__':
    print('QueueSense running at http://127.0.0.1:8000')
    serve(app, host='127.0.0.1', port=8000, threads=8)
