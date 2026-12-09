import {registerRootComponent} from 'expo';
import React, {useEffect, useState} from 'react';
import {ActivityIndicator, FlatList, Linking, Pressable, Share, StyleSheet, Text, TextInput, View} from 'react-native';

const origin = (process.env.EXPO_PUBLIC_TENDERGURU_URL || '').replace(/\/$/, '');

function Action({label, onPress, selected = false}) {
  return React.createElement(Pressable, {
    accessibilityRole: 'button', accessibilityState: {selected}, onPress,
    style: [styles.button, selected && styles.selected]
  }, React.createElement(Text, {style: styles.buttonText}, label));
}

function App() {
  const [kind, setKind] = useState('tenders');
  const [query, setQuery] = useState('');
  const [district, setDistrict] = useState('');
  const [department, setDepartment] = useState('');
  const [filter, setFilter] = useState({q:'', district:'', department:''});
  const [result, setResult] = useState({rows: [], loading: true, error: ''});
  const [actionError, setActionError] = useState('');
  const native = React.createElement;

  useEffect(() => {
    if (!/^https?:\/\/[^/]+$/.test(origin)) {
      setResult({rows: [], loading: false, error: 'Configure EXPO_PUBLIC_TENDERGURU_URL with the API origin.'});
      return;
    }
    const controller = new AbortController();
    let active = true;
    setResult({rows: [], loading: true, error: ''});
    const params = new URLSearchParams(filter);
    fetch(origin + '/api/' + kind + '?' + params, {signal: controller.signal})
      .then(response => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then(rows => { if (active) setResult({rows, loading:false, error:''}); })
      .catch(() => { if (active) setResult({rows:[], loading:false, error:'Could not load records. Check the connection and search again.'}); });
    return () => { active = false; controller.abort(); };
  }, [kind, filter]);

  async function action(callback) {
    setActionError('');
    try { await callback(); }
    catch { setActionError('This action could not be completed on your device.'); }
  }

  return native(View, {style: styles.screen},
    native(Text, {style: styles.heading}, 'TenderGuru'),
    native(View, {style: styles.actions},
      native(Action, {label:'Tenders', selected:kind === 'tenders', onPress:() => setKind('tenders')}),
      native(Action, {label:'Previous winners', selected:kind === 'awards', onPress:() => setKind('awards')}),
      origin ? native(Action, {label:'Web account', onPress:() => action(() => Linking.openURL(origin))}) : null),
    native(TextInput, {value:query, onChangeText:setQuery, placeholder:'Keyword or reference', accessibilityLabel:'Keyword or reference', style:styles.field}),
    native(TextInput, {value:district, onChangeText:setDistrict, placeholder:'Project district', accessibilityLabel:'Project district', style:styles.field}),
    native(TextInput, {value:department, onChangeText:setDepartment, placeholder:'Department', accessibilityLabel:'Department', style:styles.field}),
    native(Action, {label:'Search', onPress:() => setFilter({q:query.trim(), district:district.trim(), department:department.trim()})}),
    actionError ? native(Text, {accessibilityRole:'alert'}, actionError) : null,
    result.loading ? native(ActivityIndicator) : native(FlatList, {
      data:result.rows, keyExtractor:item => item.id, contentContainerStyle:styles.list,
      ListEmptyComponent:native(Text, {accessibilityRole:'alert'}, result.error || 'No matching records.'),
      renderItem:({item}) => {
        const isAward = kind === 'awards';
        const url = isAward ? item.source : origin + '/tenders/' + item.id;
        return native(View, {style:styles.card},
          native(Text, {style:styles.cardHeading}, isAward ? item.contractor : item.title),
          native(Text, null, [item.district, item.department].join(' · ')),
          native(Text, null, isAward ? item.title : 'Listing closes ' + item.closes),
          native(View, {style:styles.actions},
            native(Action, {label:isAward ? 'Award source' : 'Official PDF',
              onPress:() => action(() => Linking.openURL(isAward ? item.source : item.document))}),
            native(Action, {label:'Share', onPress:() => action(() => Share.share({message:item.title + '\n' + url}))})));
      }
    }));
}

const styles = StyleSheet.create({
  screen:{flex:1, backgroundColor:'#f2f4ed', padding:18, paddingTop:60, gap:10},
  heading:{fontSize:34, fontWeight:'800', color:'#173d30'},
  actions:{flexDirection:'row', flexWrap:'wrap', gap:8},
  button:{borderRadius:10, backgroundColor:'#e0ebdb', padding:11, alignSelf:'flex-start'},
  selected:{backgroundColor:'#c9f26b'},
  buttonText:{color:'#173d30', fontWeight:'700'},
  field:{borderColor:'#a7b8a8', borderWidth:1, borderRadius:10, backgroundColor:'#fff', padding:10},
  list:{gap:10, paddingBottom:24},
  card:{backgroundColor:'#fff', borderRadius:16, padding:15, gap:8},
  cardHeading:{fontSize:19, fontWeight:'750', color:'#173d30'}
});

registerRootComponent(App);
