import data from '@/data/delimitation.json';
import { initFreezeMap, initSeatsMap, type DelimData } from './modules/delimitation';

initFreezeMap(document, data as DelimData);
initSeatsMap(document, data as DelimData);
