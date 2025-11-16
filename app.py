from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
import pandas as pd
import os

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Required for flash messages

# Load the CSV data
csv_path = os.path.join('data', '2023 QS World University Rankings.csv')
df = pd.read_csv(csv_path)

# Clean the data
df = df.fillna('')
df['Rank'] = df['Rank'].astype(str)

def save_data_to_csv():
    """Helper function to save the DataFrame back to CSV"""
    try:
        df.to_csv(csv_path, index=False)
        return True
    except Exception as e:
        print(f"Error saving CSV: {e}")
        return False


@app.route('/')
def index():
    """Home page with top 100 universities"""
    top_universities = df.head(100).to_dict('records')
    return render_template('index.html', universities=top_universities)

@app.route('/university/<int:rank>')
def university_detail(rank):
    """Detail page for a specific university"""
    university = df[df['Rank'] == str(rank)]
    if university.empty:
        flash('University not found', 'error')
        return redirect(url_for('index'))
    uni_data = university.iloc[0].to_dict()
    return render_template('university_detail.html', university=uni_data)

@app.route('/search')
def search():
    """Search universities by name or location"""
    query = request.args.get('q', '').lower()
    country = request.args.get('country', '').lower()
    
    results = df.copy()
    
    if query:
        results = results[results['institution'].str.lower().str.contains(query, na=False)]
    
    if country:
        results = results[results['location'].str.lower().str.contains(country, na=False)]
    
    results = results.head(50).to_dict('records')
    return render_template('search.html', universities=results, query=query, country=country)

@app.route('/api/countries')
def get_countries():
    """API endpoint to get list of countries"""
    countries = sorted(df['location'].unique().tolist())
    return jsonify(countries)

@app.route('/api/universities')
def get_universities_api():
    """API endpoint for university data"""
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    
    start = (page - 1) * per_page
    end = start + per_page
    
    universities = df.iloc[start:end].to_dict('records')
    
    return jsonify({
        'universities': universities,
        'total': len(df),
        'page': page,
        'per_page': per_page
    })

@app.route('/statistics')
def statistics():
    """Statistics page"""
    stats = {
        'total_universities': len(df),
        'total_countries': df['location'].nunique(),
        'top_country': df['location'].value_counts().index[0],
        'top_country_count': int(df['location'].value_counts().values[0])
    }
    
    # Get top 5 countries
    top_countries = df['location'].value_counts().head(5).to_dict()
    
    return render_template('statistics.html', stats=stats, top_countries=top_countries)

@app.route('/about')
def about():
    """About page"""
    return render_template('about.html')

@app.route('/add', methods=['GET', 'POST'])
def add_university():
    """Add a new university with validation"""
    if request.method == 'POST':
        try:
            # Extract form data
            institution = request.form['institution']
            location = request.form['location']
            location_code = request.form['location_code']
            ar_score = float(request.form['ar_score'])
            er_score = float(request.form['er_score'])
            fsr_score = float(request.form['fsr_score'])
            cpf_score = float(request.form['cpf_score'])
            ifr_score = float(request.form['ifr_score'])
            isr_score = float(request.form['isr_score'])
            overall_score = float(request.form['overall_score'])
            
            # Backend Validation: Check if overall score is below 50
            if overall_score < 50:
                return jsonify({
                    'success': False,
                    'message': 'Cannot add university with overall score below 50. The minimum acceptable score is 50.'
                }), 400
            
            # Additional validations
            if not all([institution, location, location_code]):
                return jsonify({
                    'success': False,
                    'message': 'All required fields must be filled.'
                }), 400
            
            # Validate score ranges
            scores = [ar_score, er_score, fsr_score, cpf_score, ifr_score, isr_score, overall_score]
            if any(score < 0 or score > 100 for score in scores):
                return jsonify({
                    'success': False,
                    'message': 'All scores must be between 0 and 100.'
                }), 400
            
            # Add to existing DataFrame
            global df
            new_university = {
                'Rank': '',  # Temporary, will be reassigned after sorting
                'institution': institution,
                'location': location,
                'location code': location_code,
                'ar score': ar_score,
                'er score': er_score,
                'fsr score': fsr_score,
                'cpf score': cpf_score,
                'ifr score': ifr_score,
                'isr score': isr_score,
                'score scaled': overall_score,
                # Add empty values for other columns to match CSV structure
                'ar rank': '',
                'er rank': '',
                'fsr rank': '',
                'cpf rank': '',
                'ifr rank': '',
                'isr rank': '',
                'irn score': '',
                'irn rank': '',
                'ger score': '',
                'ger rank': ''
            }
            
            # Append to DataFrame
            df = pd.concat([df, pd.DataFrame([new_university])], ignore_index=True)
            
            # Convert 'score scaled' to numeric for proper sorting
            df['score scaled'] = pd.to_numeric(df['score scaled'], errors='coerce')
            
            # Sort by overall score (score scaled) in descending order
            df = df.sort_values(by='score scaled', ascending=False, ignore_index=True)
            
            # Reassign ranks based on sorted order
            df['Rank'] = range(1, len(df) + 1)
            df['Rank'] = df['Rank'].astype(str)
            
            # Save to CSV
            if save_data_to_csv():
                return jsonify({
                    'success': True,
                    'message': f'✓ University "{institution}" added successfully! It has been saved to the database.',
                    'redirect': url_for('index')
                })
            else:
                # Rollback if save failed
                df.drop(df.tail(1).index, inplace=True)
                return jsonify({
                    'success': False,
                    'message': 'Failed to save university to database. Please try again.'
                }), 500
            
        except ValueError as e:
            return jsonify({
                'success': False,
                'message': 'Invalid input. Please check your scores are numbers.'
            }), 400
        except Exception as e:
            return jsonify({
                'success': False,
                'message': f'An error occurred: {str(e)}'
            }), 500
    
    return render_template('add_university.html')

@app.route('/edit/<int:rank>', methods=['GET', 'POST'])
def edit_university(rank):
    """Edit an existing university"""
    university = df[df['Rank'] == str(rank)]
    if university.empty:
        flash('University not found!', 'error')
        return redirect(url_for('index'))

    if request.method == 'POST':
        try:
            overall_score = float(request.form['overall_score'])
            
            # Backend Validation for edit
            if overall_score < 50:
                return jsonify({
                    'success': False,
                    'message': 'Cannot update university with overall score below 50.'
                }), 400
            
            # Update the university data
            df.loc[df['Rank'] == str(rank), 'institution'] = request.form['institution']
            df.loc[df['Rank'] == str(rank), 'location'] = request.form['location']
            df.loc[df['Rank'] == str(rank), 'location code'] = request.form['location_code']
            df.loc[df['Rank'] == str(rank), 'ar score'] = float(request.form['ar_score'])
            df.loc[df['Rank'] == str(rank), 'er score'] = float(request.form['er_score'])
            df.loc[df['Rank'] == str(rank), 'fsr score'] = float(request.form['fsr_score'])
            df.loc[df['Rank'] == str(rank), 'cpf score'] = float(request.form['cpf_score'])
            df.loc[df['Rank'] == str(rank), 'ifr score'] = float(request.form['ifr_score'])
            df.loc[df['Rank'] == str(rank), 'isr score'] = float(request.form['isr_score'])
            df.loc[df['Rank'] == str(rank), 'score scaled'] = overall_score
            
            if save_data_to_csv():
                return jsonify({
                    'success': True,
                    'message': 'University updated successfully!',
                    'redirect': url_for('university_detail', rank=rank)
                })
            else:
                return jsonify({
                    'success': False,
                    'message': 'Failed to save changes to database.'
                }), 500
        except Exception as e:
            return jsonify({
                'success': False,
                'message': f'An error occurred: {str(e)}'
            }), 500
    
    return render_template('edit_university.html', university=university.iloc[0].to_dict())

@app.route('/delete/<int:rank>', methods=['POST'])
def delete_university(rank):
    """Delete a university"""
    global df
    university = df[df['Rank'] == str(rank)]
    if not university.empty:
        df = df[df['Rank'] != str(rank)]
        df['Rank'] = range(1, len(df) + 1)
        df['Rank'] = df['Rank'].astype(str)
        
        if save_data_to_csv():
            flash('University deleted successfully!', 'success')
        else:
            flash('Failed to delete university from database.', 'error')
    else:
        flash('University not found!', 'error')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)