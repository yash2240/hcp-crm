import { createSlice, configureStore } from '@reduxjs/toolkit'

const initialForm = {
  hcpName: '',
  interactionType: 'Meeting',
  date: new Date().toISOString().split('T')[0],
  time: '',
  attendees: '',
  sentiment: 'Neutral',
  topicsDiscussed: '',
  materialsShared: [],
  samplesDistributed: [],
  outcomes: '',
  followUpActions: []
}

const formSlice = createSlice({
  name: 'form',
  initialState: initialForm,
  reducers: {
    updateFormField: (state, action) => {
      const { field, value } = action.payload
      state[field] = value
    },
    setFormData: (state, action) => ({ ...state, ...action.payload }),
    addListItem: (state, action) => {
      const { field, value } = action.payload
      const trimmed = value.trim()
      if (!trimmed) return
      state[field] = [...(state[field] || []), trimmed]
    },
    removeListItem: (state, action) => {
      const { field, index } = action.payload
      state[field] = (state[field] || []).filter((_, itemIndex) => itemIndex !== index)
    }
  }
})

const chatSlice = createSlice({
  name: 'chat',
  initialState: {
    messages: [],
    chatInput: '',
    interactionId: null,
    loading: false
  },
  reducers: {
    appendMessage: (state, action) => {
      state.messages.push(action.payload)
    },
    setChatInput: (state, action) => {
      state.chatInput = action.payload
    },
    setLoading: (state, action) => {
      state.loading = action.payload
    },
    setInteractionId: (state, action) => {
      state.interactionId = action.payload
    }
  }
})

export const {
  updateFormField,
  setFormData,
  addListItem,
  removeListItem
} = formSlice.actions

export const {
  appendMessage,
  setChatInput,
  setLoading,
  setInteractionId
} = chatSlice.actions

export const store = configureStore({
  reducer: {
    form: formSlice.reducer,
    chat: chatSlice.reducer
  }
})

export { initialForm }
export default store
