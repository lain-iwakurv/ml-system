import warnings
warnings.filterwarnings('ignore', category=UserWarning)

from flask import Flask, render_template, request, jsonify
import joblib
import re
import string
import numpy as np

app = Flask(__name__)

vectorizer = joblib.load('tfidf_vectorizer.pkl')
model = joblib.load('logistic_regression_model.pkl')


def preprocess_text(text):
    if not text or text.strip() == '':
        return ""

    text = str(text).lower()
    text = re.sub(r"\b[a-z]*escape[a-z]+\b", " ", text)
    text = re.sub(r"(https?://\S+|www\.\S+)", " ", text)
    text = re.sub(r"\bhttp\w+\b|\bwww\w+\b", " ", text)
    text = re.sub(r"\S+@\S+", " ", text)
    text = re.sub(r"<.*?>", " ", text)
    text = re.sub(r"\d+", " ", text)
    text = text.translate(str.maketrans("", "", string.punctuation))
    text = re.sub(r"\b[a-z]{1,2}\b", " ", text)
    text = re.sub(r"\ba\b", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    return text

# svoi dobavlenniy

#@app.post("/api/predict")
#def api_predict():
#
#    print(model.classes_)
#    data = request.get_json(silent=True) or {}
#    text = (data.get("text") or "").strip()
#    if not text:
#        return jsonify({"error": "empty text"}), 400
#
#    try:
#        X = vectorizer.transform([text])
#
#        # --- predict ---
#        raw_pred = model.predict(X)
#        raw_pred = np.asarray(raw_pred)
#        pred = int(raw_pred.ravel()[0])
#
#        # --- predict_proba ---
#        proba = None
#        if hasattr(model, "predict_proba"):
#            raw_proba = model.predict_proba(X)
#            raw_proba = np.asarray(raw_proba)
#
#            if raw_proba.ndim == 2 and raw_proba.shape[1] > 1:
#                proba = float(raw_proba[0, 1])
#            else:
#                proba = float(raw_proba.ravel()[0])
#
#        return jsonify({
#            "pred": pred,
#            "proba": proba,
#            "classes": model.classes_.tolist()
#        })
#
#    except Exception as e:
#        return jsonify({"error": str(e)}), 500



'''
для дебага
'''
#@app.post("/api/predict")
#def api_predict():
#    data = request.get_json(silent=True) or {}
#    text = (data.get("text") or "").strip()
#
#    X = vectorizer.transform([text])
#
#    raw_pred = model.predict(X)
#    raw_proba = model.predict_proba(X)
#
#    print("PRED TYPE:", type(raw_pred))
#    print("PRED:", raw_pred)
#    print("PROBA TYPE:", type(raw_proba))
#    print("PROBA:", raw_proba)
#
#    return jsonify({"ok": True})

'''

гпт сгенерировала, не менял
'''

@app.post("/api/predict")
def api_predict():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"error": "empty text"}), 400

    try:
        X = vectorizer.transform([text])

        raw_pred = model.predict(X)[0]  # [ham, spam, phishing]
        raw_proba = model.predict_proba(X)

        ham_pred = int(raw_pred[0])
        spam_pred = int(raw_pred[1])
        phishing_pred = int(raw_pred[2])

        spam_proba = float(raw_proba[1][0][1])
        phishing_proba = float(raw_proba[2][0][1])

        return jsonify({
            "ham": ham_pred,
            "spam": spam_pred,
            "phishing": phishing_pred,
            "spam_proba": spam_proba,
            "phishing_proba": phishing_proba
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


'''
testiruem block coda ot gpt
'''
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/how-it-works')
def how_it_works():
    return render_template('how_it_works.html')


@app.route('/performance')
def performance():
    return render_template('performance.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/predict', methods=['POST'])
def predict():
    data = request.get_json()
    email_text = data.get('email_text', '')

    if not email_text or email_text.strip() == '':
        return jsonify({'error': 'Email мәтіні бос'}), 400

    clean_text = preprocess_text(email_text)

    if not clean_text:
        return jsonify({'error': 'Алдын ала өңдеуден кейін мәтін бос'}), 400

    vec = vectorizer.transform([clean_text])

    pred = model.predict(vec)[0]
    probs = np.array([
        est.predict_proba(vec)[0, 1]
        for est in model.estimators_
    ])

    result = {
        'predictions': {
            'Ham': bool(pred[0]),
            'Spam': bool(pred[1]),
            'Phishing': bool(pred[2])
        },
        'probabilities': {
            'Ham': float(probs[0]),
            'Spam': float(probs[1]),
            'Phishing': float(probs[2])
        }
    }

    return jsonify(result)


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)


