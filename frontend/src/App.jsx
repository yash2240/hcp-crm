import { useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import axios from 'axios'
import './App.css'
import {
  addListItem,
  appendMessage,
  removeListItem,
  setChatInput,
  setFormData,
  setInteractionId,
  setLoading,
  updateFormField
} from './redux/appSlice.js'

function App() {
  const dispatch = useDispatch()
  const form = useSelector((state) => state.form)
  const messages = useSelector((state) => state.chat.messages)
  const chatInput = useSelector((state) => state.chat.chatInput)
  const interactionId = useSelector((state) => state.chat.interactionId)
  const loading = useSelector((state) => state.chat.loading)

  const [materialSearch, setMaterialSearch] = useState('')
  const [sampleSearch, setSampleSearch] = useState('')
  const [followUpSearch, setFollowUpSearch] = useState('')

  const handleChange = (field, value) => {
    dispatch(updateFormField({ field, value }))
  }

  const addToList = (field, value, setSearch) => {
    const trimmed = value.trim()
    if (!trimmed) return
    dispatch(addListItem({ field, value: trimmed }))
    setSearch('')
  }

  const removeFromList = (field, index) => {
    dispatch(removeListItem({ field, index }))
  }

  const sendMessage = async () => {
    const text = chatInput.trim()
    if (!text) return

    dispatch(appendMessage({ sender: 'user', text }))
    dispatch(setChatInput(''))
    dispatch(setLoading(true))

    try {
      const payload = {
        message: text,
        current_form: form
      }
      if (interactionId) {
        payload.interaction_id = interactionId
      }

      const res = await axios.post('http://127.0.0.1:8000/chat', payload)
      const data = res.data

      if (data.form) {
        dispatch(setFormData(data.form))
      }

      if (data.interaction_id) {
        dispatch(setInteractionId(data.interaction_id))
      }

      dispatch(appendMessage({ sender: 'bot', text: data.reply || 'No response received.' }))
    } catch (err) {
      console.error('Chat request failed:', err)
      dispatch(appendMessage({ sender: 'bot', text: 'Error: could not reach the server.' }))
    } finally {
      dispatch(setLoading(false))
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      sendMessage()
    }
  }

  return (
    <div className="app-container">
      <div className="form-panel">
        <h2>HCP Interaction Form</h2>

        <label>
          HCP Name
          <input
            type="text"
            value={form.hcpName}
            onChange={(e) => handleChange('hcpName', e.target.value)}
          />
        </label>

        <label>
          Interaction Type
          <select
            value={form.interactionType}
            onChange={(e) => handleChange('interactionType', e.target.value)}
          >
            <option>Meeting</option>
            <option>Call</option>
            <option>Email</option>
            <option>Conference</option>
          </select>
        </label>

        <div className="form-row">
          <label>
            Date
            <input
              type="date"
              value={form.date}
              onChange={(e) => handleChange('date', e.target.value)}
            />
          </label>

          <label>
            Time
            <input
              type="time"
              value={form.time}
              onChange={(e) => handleChange('time', e.target.value)}
            />
          </label>
        </div>

        <label>
          Attendees
          <input
            type="text"
            value={form.attendees}
            onChange={(e) => handleChange('attendees', e.target.value)}
            placeholder="Enter names or search..."
          />
        </label>

        <div className="sentiment-group">
          <p>Observed/Inferred HCP Sentiment</p>
          <div className="sentiment-options">
            {['Positive', 'Neutral', 'Negative'].map(option => (
              <label key={option} className="sentiment-option">
                <input
                  type="radio"
                  name="sentiment"
                  value={option}
                  checked={form.sentiment === option}
                  onChange={(e) => handleChange('sentiment', e.target.value)}
                />
                {option}
              </label>
            ))}
          </div>
        </div>

        <label>
          Topics Discussed
          <textarea
            value={form.topicsDiscussed}
            onChange={(e) => handleChange('topicsDiscussed', e.target.value)}
          />
        </label>

        <div className="list-section">
          <p className="list-section-title">Materials Shared / Samples Distributed</p>

          <p className="list-subtitle">Materials Shared</p>
          {form.materialsShared.length === 0 && (
            <p className="empty-text">No materials added.</p>
          )}
          {form.materialsShared.map((item, i) => (
            <div key={i} className="list-item">
              {item}
              <button type="button" onClick={() => removeFromList('materialsShared', i)}>×</button>
            </div>
          ))}
          <div className="search-add-row">
            <input
              type="text"
              value={materialSearch}
              onChange={(e) => setMaterialSearch(e.target.value)}
              placeholder="Search or add material..."
              onKeyDown={(e) => e.key === 'Enter' && addToList('materialsShared', materialSearch, setMaterialSearch)}
            />
            <button type="button" onClick={() => addToList('materialsShared', materialSearch, setMaterialSearch)}>
              🔍 Search/Add
            </button>
          </div>

          <p className="list-subtitle">Samples Distributed</p>
          {form.samplesDistributed.length === 0 && (
            <p className="empty-text">No samples added.</p>
          )}
          {form.samplesDistributed.map((item, i) => (
            <div key={i} className="list-item">
              {item}
              <button type="button" onClick={() => removeFromList('samplesDistributed', i)}>×</button>
            </div>
          ))}
          <div className="search-add-row">
            <input
              type="text"
              value={sampleSearch}
              onChange={(e) => setSampleSearch(e.target.value)}
              placeholder="Add sample..."
              onKeyDown={(e) => e.key === 'Enter' && addToList('samplesDistributed', sampleSearch, setSampleSearch)}
            />
            <button type="button" onClick={() => addToList('samplesDistributed', sampleSearch, setSampleSearch)}>
              + Add Sample
            </button>
          </div>
        </div>

        <label>
          Outcomes
          <textarea
            value={form.outcomes}
            onChange={(e) => handleChange('outcomes', e.target.value)}
            placeholder="Key outcomes or agreements..."
          />
        </label>

        <div className="list-section">
          <p className="list-section-title">Follow-up Actions</p>
          {form.followUpActions.length === 0 && (
            <p className="empty-text">No follow-up actions added.</p>
          )}
          {form.followUpActions.map((item, i) => (
            <div key={i} className="list-item">
              {item}
              <button type="button" onClick={() => removeFromList('followUpActions', i)}>×</button>
            </div>
          ))}
          <div className="search-add-row">
            <input
              type="text"
              value={followUpSearch}
              onChange={(e) => setFollowUpSearch(e.target.value)}
              placeholder="Add follow-up action..."
              onKeyDown={(e) => e.key === 'Enter' && addToList('followUpActions', followUpSearch, setFollowUpSearch)}
            />
            <button type="button" onClick={() => addToList('followUpActions', followUpSearch, setFollowUpSearch)}>
              + Add Action
            </button>
          </div>
        </div>
      </div>

      <div className="chat-panel">
        <h2>Chat</h2>

        <div className="messages-list">
          {messages.map((msg, i) => (
            <div key={i} className={`message ${msg.sender}`}>
              {msg.text}
            </div>
          ))}
          {loading && <div className="message bot">Thinking...</div>}
        </div>

        <div className="chat-input-row">
          <input
            type="text"
            value={chatInput}
            onChange={(e) => dispatch(setChatInput(e.target.value))}
            onKeyDown={handleKeyDown}
            placeholder="Type a message..."
            disabled={loading}
          />
          <button onClick={sendMessage} disabled={loading}>Send</button>
        </div>
      </div>
    </div>
  )
}

export default App