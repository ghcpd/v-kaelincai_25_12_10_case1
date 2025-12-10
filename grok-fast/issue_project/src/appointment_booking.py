from flask import Flask, request, jsonify
from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import requests
import datetime

app = Flask(__name__)

engine = create_engine('sqlite:///appointments.db')
Base = declarative_base()

class Appointment(Base):
    __tablename__ = 'appointments'
    id = Column(Integer, primary_key=True)
    user_id = Column(String)
    datetime = Column(DateTime)
    service = Column(String)
    status = Column(String, default='booked')

Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)

@app.route('/appointments', methods=['POST'])
def book_appointment():
    data = request.json
    # No validation - can crash on missing fields
    # No idempotency - duplicate requests create duplicates
    # Synchronous call - can timeout
    response = requests.get('http://calendar.api/check_availability', params={'datetime': data['datetime']}, timeout=5)
    if response.status_code != 200:
        # No proper error handling - raises exception
        raise Exception('Calendar unavailable')
    # Save to DB - no transaction, can leave inconsistent state
    session = Session()
    appt = Appointment(user_id=data['user_id'], datetime=datetime.datetime.fromisoformat(data['datetime']), service=data['service'])
    session.add(appt)
    session.commit()
    return jsonify({'id': appt.id, 'status': 'booked'})

if __name__ == '__main__':
    app.run(debug=True)